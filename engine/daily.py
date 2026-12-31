"""Jornada NBA según ESPN. Las fechas de corte usan hora del Este."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from engine.scenarios import analyze, REG, PLAY

ET = ZoneInfo("America/New_York")
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
LOG = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes"
CODES = dict(GS="GSW", NY="NYK", NO="NOP", WSH="WAS", UTAH="UTA", SA="SAS")
FIELDS = ("points", "totalRebounds", "assists", "blocks", "steals")


def code(team):
    raw = team["abbreviation"]
    return CODES.get(raw, raw)


def get(url):
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=2, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
        response = session.get(url, timeout=15)
        response.raise_for_status()
        return response.json()


def collect(day, db=None):
    stamp = datetime.now(ET)
    if day != stamp.date():
        raise ValueError("Las plantillas actuales solo permiten analizar hoy")
    board = get(f"{BASE}/scoreboard?dates={day:%Y%m%d}")
    players, errors, games = [], [], []
    for event in board["events"]:
        if event["season"]["type"] not in (2, 3):
            continue
        match = event["competitions"][0]
        status = event["status"]["type"]
        games.append(dict(game=event["shortName"], state=status["name"], start=event["date"]))
        if status["name"] in ("STATUS_POSTPONED", "STATUS_CANCELED"):
            continue
        a, b = match["competitors"]
        for side, other in ((a,b), (b,a)):
            try:
                roster = get(f"{BASE}/teams/{side['id']}/roster")["athletes"]
                if not roster:
                    raise ValueError("Plantilla vacía")
                for athlete in roster:
                    injury = ", ".join(i["status"] for i in athlete.get("injuries", []))
                    players.append(dict(player_name=athlete["displayName"], id=athlete["id"],
                        birth_date=athlete.get("dateOfBirth","")[:10], injury=injury,
                        team=code(side["team"]), opponent=code(other["team"]),
                        location=side["homeAway"].upper(), arena=match.get("venue",{}).get("fullName"),
                        year=event["season"]["year"], season_type=REG if event["season"]["type"]==2 else PLAY,
                        state=status["name"], start=event["date"]))
            except (requests.RequestException, KeyError, ValueError) as exc:
                errors.append([side["id"], str(exc)])
    if db is not None:
        from data.history_queries import historical_input
        keys=dict(db.execute("SELECT espn_player_id,candidate_key FROM active_inventory WHERE snapshot_date=?",(day.isoformat(),)))
        for p in players:
            if "Out" in p["injury"] or p["id"] not in keys:
                continue
            context=historical_input(db,keys[p["id"]],day.isoformat())
            label=f"{p['year']-1}-{p['year']%100:02}"
            valid=db.execute("""SELECT status FROM season_coverage WHERE espn_player_id=? AND season_end=? AND cutoff=?""",
                (p["id"],p["year"],context["cutoff"])).fetchall()
            if context["identity_status"]=="VERIFIED" and valid and all(r[0]=="COUNT_RECONCILED" for r in valid):
                p["season_rows"]=[r for r in context["game_history"] if r["season"]==label]
        return dict(date=day.isoformat(),captured=stamp.isoformat(),games=games,players=players,errors=errors)

    def load(p):
        if "Out" in p["injury"]:
            return
        try:
            p["log"] = get(f"{LOG}/{p['id']}/gamelog?season={p['year']}")
        except (requests.RequestException, ValueError) as exc:
            errors.append([p["player_name"], str(exc)])
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(load, players))
    return dict(date=day.isoformat(), captured=stamp.isoformat(), games=games,
                players=players, errors=errors)


def history(log, day, year):
    rows = []
    for block in log["seasonTypes"]:
        label = block["displayName"]
        if label.split(" ", 1)[-1] not in (REG, "Postseason", PLAY):
            continue
        phase = REG if label.endswith(REG) else PLAY
        for group in block["categories"]:
            for line in group.get("events", []):
                gid = line["eventId"]
                game = log["events"][gid]
                dt = datetime.fromisoformat(game["gameDate"]).astimezone(ET).date()
                if dt >= day:
                    continue
                values = dict(zip(log["names"], line["stats"], strict=True))
                hits = sum(int(values[k]) >= 10 for k in FIELDS)
                rows.append(dict(game_id=gid, game_date=dt.isoformat(), dd=int(hits>=2),
                    team=code(game["team"]), opponent=code(game["opponent"]),
                    season=f"{year-1}-{year%100:02}", season_type=phase,
                    location="HOME" if game["team"]["id"] == game["homeTeamId"] else "AWAY"))
    return rows


def strongest(result):
    # Cada hito aporta como máximo una conexión. No sumar subconjuntos solapados.
    best = {"points": 0}
    for scenario in result["scenarios"]:
        for match in scenario["matches"]:
            facts = match["evidence"]
            words = facts.get("gematria", [])
            direct = match["relation"] == "igual"
            core = any(w.startswith("DOUBLE DOUBLE (") for w in words)
            points = (4 if core else 2 if words else 0) + int(direct)
            points += int("fecha" in facts) + int("next_game" in facts)
            if points > best["points"]:
                best = dict(points=points, dd=scenario["next_dd"], scopes=scenario["scopes"],
                            **match)
    return best


def rank(data):
    day = datetime.fromisoformat(data["date"]).date()
    ranked, skipped = [], []
    for p in data["players"]:
        name = p["player_name"]
        if "log" not in p and "season_rows" not in p:
            skipped.append([name, p["injury"] or "Sin registro"])
            continue
        try:
            rows = p["season_rows"] if "season_rows" in p else history(p["log"], day, p["year"])
            if not rows:
                skipped.append([name, "Sin apariciones anteriores en ESPN"])
                continue
            result = analyze(dict(p, game_history=rows, season_only=True,
                                  season=f"{p['year']-1}-{p['year']%100:02}"), day)
            season = result["stats"]["total / temporada"]
            ranked.append(dict(player=name, team=p["team"], opponent=p["opponent"],
                state=p["state"], injury=p["injury"], dd=season["dd"], games=season["games"],
                recent=result["recent_rate"], sample=result["sample"], best=strongest(result),
                scenarios=result["scenarios"]))
        except (KeyError, ValueError, TypeError) as exc:
            data["errors"].append([name, str(exc)])
    ranked.sort(key=lambda r: (-r["best"]["points"], -r["recent"], -r["games"], r["player"]))
    return dict(date=data["date"], captured=data["captured"], games=data["games"],
                errors=data["errors"], excluded=skipped, ranking=ranked)


def report(d):
    lines = [f"# NBA · {d['date']} · Conexiones de doble doble",
             f"ESPN · {d['captured']} · {len(d['games'])} partidos · "
             f"{len(d['ranking'])} evaluados · {len(d['excluded'])} excluidos · {len(d['errors'])} errores",
             "Solo temporada actual hasta ayer. Puntos de coincidencia exploratorios. "
             "La presencia en plantilla no confirma participación."]
    for pending, title in [(True, "Por comenzar"), (False, "Iniciados o cerrados · referencia")]:
        lines.extend(["", f"## {title}", "|Jugador|Partido|DD/PJ|Últimos|Puntos|Mejor conexión|Aviso ESPN|",
                      "|---|---|---|---|---|---|---|"])
        for r in d["ranking"]:
            if (r["state"] == "STATUS_SCHEDULED") != pending:
                continue
            b = r["best"]
            reason = "—"
            if b["points"]:
                facts = b["evidence"]
                ref = [("PJ " if k == "next_game" else "") + facts[k][0] for k in ("gematria","fecha","next_game") if k in facts]
                reason = (f"DD {b['dd']} ({b['scopes'][0]}) · {b['relation']} {b['value']} · "
                          + " + ".join(ref)).replace("|", "/")
            lines.append(f"|{r['player']}|{r['team']} vs {r['opponent']}|{r['dd']}/{r['games']}|"
                         f"{round(r['recent']*r['sample'])}/{r['sample']}|{b['points']}|{reason}|{r['injury']}|")
    return "\n\n".join(lines[:3]) + "\n\n" + "\n".join(lines[3:]) + "\n"


if __name__ == "__main__":
    if "--sqlite" in sys.argv:
        from data.history_store import connect_history
        db=connect_history(".career/history.sqlite")
        try:
            data=collect(datetime.now(ET).date(),db)
        finally:
            db.close()
    else:
        data = collect(datetime.now(ET).date())
    output = rank(data)
    Path("jornada.json").write_text(json.dumps(output, ensure_ascii=False, indent=2))
    Path("jornada.md").write_text(report(output))
    if output["errors"] or (output["games"] and not output["ranking"]):
        sys.exit("Cobertura incompleta. Revisar jornada.json")
