"""Proyecciones condicionales con temporadas de ESPN."""

import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta, date
from pathlib import Path

import requests

from engine.daily import LOG, BASE, ET, code, get, REG, PLAY
from engine.scenarios import analyze, TEAMS, surname

CACHE = Path(".career")
ERRORS = (StopIteration, ValueError, KeyError, TypeError, requests.RequestException)


def calendar(day, days):
    teams = {}
    for offset in range(days):
        target = day + timedelta(days=offset)
        for event in get(f"{BASE}/scoreboard?dates={target:%Y%m%d}")["events"]:
            state = event["status"]["type"]["name"]
            if (
                target.isoformat() in CUP
                or event["season"]["type"] not in (2, 3)
                or state in ("STATUS_POSTPONED", "STATUS_CANCELED")
            ):
                continue
            match = event["competitions"][0]
            a, b = match["competitors"]
            for side, other in ((a, b), (b, a)):
                teams.setdefault(side["id"], []).append(
                    dict(
                        date=target.isoformat(),
                        game_id=event["id"],
                        state=state,
                        team=code(side["team"]),
                        opponent=code(other["team"]),
                        year=event["season"]["year"],
                        location=side["homeAway"].upper(),
                        arena=match.get("venue", {}).get("fullName"),
                        season_type=REG if event["season"]["type"] == 2 else PLAY,
                    )
                )
    return teams


BOX = (
    "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
    "espn_nba_player_boxscores/player_box_{}.csv"
)
CUP = {"2023-12-09", "2024-12-17", "2025-12-16", "2026-12-11"}


def boxes(year, refresh):
    path = CACHE / ("live" if refresh else "box") / f"{year}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if refresh or not path.exists():
        r = requests.get(BOX.format(year), timeout=90)
        r.raise_for_status()
        if not r.content.startswith(b"game_id,"):
            raise ValueError(f"Archivo inválido {year}")
        path.write_bytes(r.content)
    return path


def archive(players, day, year, refresh=True, *, sources=None, issues=None):
    paths = (
        sources
        if sources is not None
        else [boxes(y, refresh and y == year) for y in range(2004, year + 1)]
    )
    histories = defaultdict(list)
    last = ""
    for path in paths:
        with path.open(encoding="utf8", newline="") as stream:
            reader = csv.reader(stream)
            names = next(reader)
            indices = [
                names.index(k)
                for k in (
                    "game_id",
                    "season",
                    "season_type",
                    "game_date",
                    "athlete_id",
                    "team_abbreviation",
                    "opponent_team_abbreviation",
                    "home_away",
                    "did_not_play",
                    "points",
                    "rebounds",
                    "assists",
                    "steals",
                    "blocks",
                )
            ]
            extra = {
                key: names.index(key)
                for key in ("game_date_time", "team_id", "opponent_team_id")
                if key in names
            }
            minutes = names.index("minutes") if "minutes" in names else None
            for row in reader:
                gid, y, kind, dt, pid, team, rival, loc, dnp, *stats = (
                    row[i] for i in indices
                )
                if kind not in ("2", "3") or dt >= day.isoformat() or dt in CUP:
                    continue
                last = max(last, dt)
                if pid not in players or dnp.lower() != "false" or not any(stats):
                    continue
                if minutes is not None and not row[minutes].strip():
                    continue
                team = {"NJ": "BKN", "SEA": "OKC"}.get(team, team)
                rival = {"NJ": "BKN", "SEA": "OKC"}.get(rival, rival)
                if (
                    code({"abbreviation": team}) not in TEAMS
                    or code({"abbreviation": rival}) not in TEAMS
                ):
                    continue
                try:
                    values = [int(v) for v in stats]
                    if (
                        min(values) < 0
                        or loc.upper() not in ("HOME", "AWAY")
                        or team == rival
                    ):
                        raise ValueError("Contexto inválido")
                except ValueError:
                    if issues is not None:
                        issues.append((pid, gid, "Datos incompletos o inválidos"))
                    continue
                histories[pid].append(
                    dict(
                        game_id=gid,
                        game_date=dt,
                        season=f"{int(y)-1}-{y[-2:]}",
                        season_type=REG if kind == "2" else PLAY,
                        team=code({"abbreviation": team}),
                        opponent=code({"abbreviation": rival}),
                        location=loc.upper(),
                        dd=int(sum(v >= 10 for v in values) >= 2),
                        **{key: row[i] for key, i in extra.items()},
                    )
                )
    return histories, last


def totals(pid):
    counts = {}
    for kind, phase in [(2, REG), (3, PLAY)]:
        d = get(f"{LOG}/{pid}/stats?seasontype={kind}")
        for category in d.get("categories", []):
            if category["name"] != "averages":
                continue
            if not category["displayName"].startswith(
                "Regular" if kind == 2 else "Postseason"
            ):
                continue
            for row in category["statistics"]:
                key = f'{row["season"]["year"]}-{phase}'
                if row.get("teamId"):
                    counts[key] = counts.get(key, 0) + int(row["stats"][0])
    return counts


def convergence(result):
    """Una única puntuación por hito, incluso cuando varios grupos coinciden."""
    ranked = []
    for scenario in result["scenarios"]:
        families = {}
        for match in scenario["matches"]:
            facts = match["evidence"]
            exact = match["relation"] == "igual"

            def add(group, label, weight):
                points = weight if exact else 1
                if group not in families or families[group]["points"] < points:
                    families[group] = dict(
                        points=points,
                        label=label,
                        value=match["value"],
                        relation=match["relation"],
                    )

            for label in facts.get("gematria", []):
                word = label.rsplit(" (", 1)[0]
                if word == "DOUBLE DOUBLE":
                    add("DD", label, 4)
                elif word in (
                    result["player"],
                    surname(result["player"]),
                ) or word.endswith(" DOUBLE DOUBLE"):
                    add("jugador", label, 2)
                else:
                    add("partido", label, 2)
            for label in facts.get("fecha", []):
                group = (
                    "edad"
                    if "cumpleaños" in label
                    else (
                        "debut"
                        if "debut" in label
                        else "calendario" if "jornada" in label else "intervalos"
                    )
                )
                add(group, label, 1)
            for label in facts.get("next_game", []):
                add("PJ", label, 1)
        ranked.append(
            dict(
                dd=scenario["next_dd"],
                scopes=scenario["scopes"],
                points=sum(f["points"] for f in families.values()),
                families=families,
            )
        )
    return sorted(ranked, key=lambda x: (-len(x["families"]), -x["points"], x["dd"]))


def project(player, rows):
    branches = [([], [])]
    observed = sorted(rows, key=lambda r: r["game_date"])
    recent = observed[-20:]
    for fixture in player["fixtures"][:3]:
        day = date.fromisoformat(fixture["date"])
        year = fixture["year"]
        season = f"{year-1}-{year%100:02}"
        following = []
        for assumptions, extra in branches:
            result = analyze(
                dict(player, **fixture, season=season, game_history=observed + extra),
                day,
            )
            hits = convergence(result)
            yield dict(
                **fixture,
                player=player["player_name"],
                id=player["id"],
                injury=player["injury"],
                prior=assumptions,
                alerts=result["alerts"],
                recent=[sum(g["dd"] for g in recent), len(recent)],
                coverage=player.get("coverage", "UNVERIFIED"),
                career=result["stats"]["total / carrera"],
                regular=result["stats"][REG + " / carrera"],
                season_stats=result["stats"]["total / temporada"],
                hits=hits,
            )
            for outcome, dd in [("ausente", None), ("sin DD", 0), ("DD", 1)]:
                hypothetical = (
                    []
                    if dd is None
                    else [
                        dict(fixture, game_date=fixture["date"], season=season, dd=dd)
                    ]
                )
                following.append(
                    (
                        assumptions + [fixture["date"] + " " + outcome],
                        extra + hypothetical,
                    )
                )
        branches = following


def validate(rows, expected):
    counts = defaultdict(int)
    for g in rows:
        counts[f'{int(g["season"][:4])+1}-{g["season_type"]}'] += 1
    return {
        k: [counts[k], expected.get(k)]
        for k in sorted(set(counts) | set(expected))
        if counts[k] != expected.get(k)
    }


def evaluate(players, histories, checks, stamp, last):
    excluded, forecasts = [], []
    for player in players:
        pid = player["id"]
        rows = histories.get(pid, [])
        reason = None
        if not rows:
            reason = player.get("coverage", "Sin partidos registrados")
        elif not checks.get(pid):
            reason = "Sin totales ESPN"
        else:
            reason = validate(rows, checks[pid])
        if reason:
            excluded.append([player["player_name"], reason])
            continue
        try:
            batch = list(project(player, rows))
            forecasts.extend(batch)
        except ERRORS as exc:
            excluded.append([player["player_name"], str(exc)])

    def order(r):
        best = r["hits"][0] if r["hits"] else {"families": {}, "points": 0}
        n, m = r["recent"]
        return r["date"], -len(best["families"]), -best["points"], -n / m, r["player"]

    return dict(
        captured=stamp.isoformat(),
        last=last,
        excluded=excluded,
        projections=sorted(forecasts, key=order),
    )


def reconcile(pid, rows, checks, day):
    """Sustituir solo bloques cuyo número de apariciones cuadre con ESPN."""
    from engine.daily import history

    for key, (_, expected) in validate(rows, checks).items():
        year, phase = key.split("-", 1)
        if not expected:
            continue
        try:
            log = get(f"{LOG}/{pid}/gamelog?season={year}")
            alternate = [
                g
                for g in history(log, day, int(year))
                if g["season_type"] == phase
                and g["game_date"] not in CUP
                and g["team"] in TEAMS
                and g["opponent"] in TEAMS
            ]
            if len(alternate) == expected:
                rows = [
                    g
                    for g in rows
                    if f'{int(g["season"][:4])+1}-{g["season_type"]}' != key
                ]
                rows.extend(alternate)
        except ERRORS:
            continue
    return rows


def report(d):
    lines = [
        "# Proyecciones de doble doble",
        "",
        f"Corte de resultados hasta {d['last']} · ESPN y hoopR · {len(d['excluded'])} excluidos.",
        "Incluye conteos reconciliados y carreras certificadas. Consulta coverage en el JSON.",
        "Orden por familias, puntos y frecuencia reciente. PJ = próximo partido jugado.",
        "Cada fila presupone participación en el partido objetivo. Los partidos previos son hipótesis.",
        "Se muestran los diez primeros por día y supuesto común. Las ramas mixtas están en el JSON.",
        "Se omiten bajas actuales y partidos iniciados. Los puntos no son probabilidades.",
    ]
    sections = defaultdict(list)
    for r in d["projections"]:
        if r["state"] != "STATUS_SCHEDULED" or "Out" in r["injury"] or not r["hits"]:
            continue
        prior = {s[11:] for s in r["prior"]}
        if len(prior) > 1:
            continue
        sections[r["date"], next(iter(prior), "primer partido")].append(r)
    for (dt, prior), group in sections.items():
        lines.extend(
            [
                "",
                f"## {dt} · {prior}",
                "",
                "|Jugador|Partido|DD/PJ observados antes del partido|Hito DD|Familias · puntos|Conexiones|",
                "|---|---|---|---|---|---|",
            ]
        )
        for r in group[:10]:
            b = r["hits"][0]
            facts = []
            for k, f in b["families"].items():
                label = f["label"].replace("|", "‖")
                facts.append(f'{k} · {f["relation"]} {f["value"]} · {label}')
            c = r["career"]
            lines.append(
                f'|{r["player"]} {r["injury"]}|{r["team"]} vs {r["opponent"]}|'
                f'{c["dd"]}/{c["games"]}|{b["dd"]} · {b["scopes"][0]}|'
                f'{len(facts)} · {b["points"]}|{"<br>".join(facts)}|'
            )
    return "\n".join(lines) + "\n"


def run(days=4, db_path=".career/history.sqlite"):
    from data.history_queries import historical_input
    from data.history_store import connect_history
    from data.history_sync import sync
    from data.history_sources import capture

    stamp = datetime.now(ET)
    day = stamp.date()
    players = []
    for tid, fixtures in calendar(day, days).items():
        roster = get(f"{BASE}/teams/{tid}/roster")["athletes"]
        if not roster:
            raise ValueError(f"Sin plantilla {tid}")
        for a in roster:
            players.append(
                dict(
                    id=a["id"],
                    player_name=a["displayName"],
                    birth_date=(a.get("dateOfBirth") or "")[:10],
                    injury=", ".join(i["status"] for i in a.get("injuries", [])),
                    fixtures=fixtures,
                )
            )
    if not players:
        return evaluate([], {}, {}, stamp, "sin jornada")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    db = connect_history(db_path)
    snapshot = day.isoformat()
    histories, checks = {}, {}
    try:
        if (
            not db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='dd_snapshot'"
            ).fetchone()
            or not db.execute(
                "SELECT 1 FROM dd_snapshot WHERE snapshot=?", (snapshot,)
            ).fetchone()
        ):
            sync(db, capture(day))
        cutoff = (day - timedelta(days=1)).isoformat()
        last = db.execute(
            "SELECT MAX(game_date) FROM player_games WHERE game_date<=?", (cutoff,)
        ).fetchone()[0]
        if not last or (
            last < cutoff
            and any(
                e["season"]["type"] in (2, 3) and e["status"]["type"]["completed"]
                for e in get(f"{BASE}/scoreboard?dates={cutoff.replace('-','')}")[
                    "events"
                ]
            )
        ):
            raise ValueError(f"Historial desactualizado al {cutoff}")
        keys = dict(
            db.execute(
                "SELECT espn_player_id,candidate_key FROM active_inventory WHERE snapshot_date=?",
                (snapshot,),
            )
        )
        for player in players:
            pid = player["id"]
            if pid not in keys:
                continue
            context = historical_input(db, keys[pid], snapshot)
            player["coverage"] = context["coverage"]
            player["debut_date"] = context["debut_date"]
            player["full_name"] = context["full_name"]
            if (
                context["coverage"] not in ("CERTIFIED", "COUNT_RECONCILED")
                or context["team"] != player["fixtures"][0]["team"]
            ):
                continue
            histories[pid] = context["game_history"]
            checks[pid] = {
                f"{y}-{REG if kind=='REGULAR' else PLAY}": target
                for y, kind, target in db.execute(
                    "SELECT season_end,season_type,expected_games FROM season_coverage WHERE espn_player_id=? AND cutoff=? AND status='COUNT_RECONCILED'",
                    (pid, cutoff),
                )
            }
    finally:
        db.close()
    return evaluate(players, histories, checks, stamp, last)


if __name__ == "__main__":
    data = run()
    Path("proyecciones.json").write_text(json.dumps(data, ensure_ascii=False))
    Path("proyecciones.md").write_text(report(data))
    if data["excluded"] and not data["projections"]:
        raise SystemExit("Sin historiales verificados")
