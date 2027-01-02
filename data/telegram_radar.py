"""Daily DD Radar selection and presentation. Reads published evidence only."""

from datetime import date, timedelta
from zoneinfo import ZoneInfo
import math

CITY = ZoneInfo("America/Mexico_City")
RANK = {"S": 3, "A+": 2, "A": 1}
STATUS = {
    "Unknown": "Desconocido",
    "Questionable": "Cuestionable",
    "Probable": "Probable",
    "Available": "Disponible",
}
MINIMUM = 7
MAXIMUM = 14


def stars(row):
    p = row["sports"]["probability"]
    return RANK[row["grade"]] + int(p >= 0.4) + int(p >= 0.7)


def valid_number(x):
    return type(x) in (int, float) and math.isfinite(x)


def qualifies(row):
    p = row["sports"]["probability"]
    minutes = ((row.get("rotation") or {}).get("estimate") or {}).get("minutes")
    player = row["player"]
    return bool(
        row["grade"] in RANK
        and row["availability"] in STATUS
        and valid_number(p)
        and 0 <= p <= 1
        and valid_number(minutes)
        and minutes > 0
        and player.get("identity_status") == "VERIFIED"
        and player.get("nba_player_id")
        and str(player.get("espn_player_id") or "").isdecimal()
    )


def key(row):
    player = row["player"]
    return player["next_game"]["game_id"] + "/" + player["espn_player_id"]


def priority(row):
    return (
        -stars(row),
        -RANK[row["grade"]],
        -row["sports"]["probability"],
        int(row["player"]["espn_player_id"]),
    )


def select(rows):
    ordered = sorted((r for r in rows if qualifies(r)), key=priority)
    pool = {key(r): stars(r) for r in ordered}
    n = min(MAXIMUM, max(MINIMUM, sum(s >= 2 for s in pool.values())))
    return dict(
        selected=list(pool)[:n],
        reserves=list(pool)[n:],
        stars=pool,
        claimed=[],
        replaced=[],
    )


def claim(plan, blocked, due):
    """Only replace medically excluded players, never recycle an attempted slot."""
    selected = plan["selected"]
    spent = plan["claimed"]
    held = set(selected) - blocked | set(spent)
    for i, k in enumerate(selected):
        if k in spent or k not in blocked:
            continue
        replacement = next(
            (
                r
                for r in plan["reserves"]
                if r in due
                and r not in blocked
                and r not in spent
                and (plan["stars"][r] >= 2 or len(held) < MINIMUM)
            ),
            None,
        )
        if replacement:
            plan["reserves"].remove(replacement)
            plan["replaced"].append([k, replacement])
            selected[i] = replacement
            held.add(replacement)
    fresh = [k for k in selected if k in due and k not in blocked and k not in spent][
        : max(0, MAXIMUM - len(spent))
    ]
    spent.extend(fresh)
    return fresh


MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
DAYS = dict(
    zip(
        "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
        "lunes martes miércoles jueves viernes sábado domingo".split(),
    )
)


def scope_text(row, game):
    scope = (row.get("scope") or {}).get("label", "")
    phase, _, label = scope.rpartition(" / ")
    end = {"Regular Season": " en temporada regular", "Playoffs": " en playoffs"}.get(
        phase, ""
    )
    side = (
        "como local"
        if game.get("location") == "HOME"
        else "como visitante" if game.get("location") == "AWAY" else "en esa sede"
    )
    words = {
        "HOME": "como local",
        "AWAY": "como visitante",
        "carrera": "de carrera",
        "temporada": "esta temporada",
        "rival": "contra el rival",
        "equipo": "con su equipo",
        "división rival": "contra la división rival",
        "conferencia rival": "contra la conferencia rival",
        "conferencia": "contra la conferencia rival",
        "mes": (
            "en " + MONTHS[date.fromisoformat(game["game_date"]).month - 1]
            if game.get("game_date")
            else "en el mes"
        ),
        "sede": side,
        "día": "el mismo día de la semana",
        "duelo": "en este duelo",
        "duelo de equipos": "en este duelo",
        "arena": "en este recinto",
        **{k: "en " + v for k, v in DAYS.items()},
    }
    if label.startswith("temporada") and end == " en temporada regular":
        end = ""
    if row.get("temporal_role") and label == "mes" and end == " en temporada regular":
        end = ""
    return " ".join(words.get(x, x) for x in label.split(" y ")) + end


def temporal(r, analysis, game):
    op = r["operation"]
    role = r["temporal_role"]
    n = r["input_value"]
    units = {
        "total_days": "días",
        "days": "días",
        "weeks": "semanas completas",
        "total_months": "meses completos",
        "years": "años completos",
        "day_of_year": "día del año",
        "days_left_in_year": "días para terminar el año",
    }
    context = {
        "since_debut": "desde el debut",
        "since_last_dd": "desde su último DD",
        "since_last_game": "desde su último partido",
        "until_birthday": "hasta su cumpleaños",
        "since_birthday": "desde su cumpleaños",
        "age": "desde su nacimiento",
        "since_debut_anniversary": "desde el aniversario de su debut",
        "until_debut_anniversary": "hasta el aniversario de su debut",
        "since_team_join": "desde su llegada al equipo",
        "since_team_matchup": "desde el último duelo",
        "since_last_season_dd": "desde su último DD de temporada",
        "game_date": "",
    }.get(role, role)
    if op.startswith("CONCAT_"):
        start = date.fromisoformat(r["start_date"])
        end = date.fromisoformat(r["end_date"])
        if op == "CONCAT_weeks_remaining_week_days":
            a, b = divmod((end - start).days, 7)
            unit = "semanas"
        elif op == "CONCAT_total_months_remaining_days":
            from calendar import monthrange

            a = (end.year - start.year) * 12 + end.month - start.month

            def anchor(m):
                y, idx = divmod(start.month - 1 + m, 12)
                return date(
                    start.year + y,
                    idx + 1,
                    min(start.day, monthrange(start.year + y, idx + 1)[1]),
                )

            if anchor(a) > end:
                a -= 1
            b = (end - anchor(a)).days
            unit = "meses"
        else:
            return None
        if int(f"{a}{b}") != n:
            return None
        text = f"{a} {unit} y {b} días (concatenación {a} ‖ {b} = {n})"
    elif op in units:
        text = f"{n} {units[op]}"
    else:
        formula = next(
            (
                v
                for v in analysis.get("calendar", {}).get("game", {}).get("values", [])
                if v["key"] == op and v["value"] == n
            ),
            None,
        )
        if not formula:
            return None
        text = f'{r["start_date"]} · {formula["operation"]} = {n}'
    return " ".join(x for x in (text, context, scope_text(r, game)) if x)


def connections(analysis, game=None):
    game = game or {}
    choices = []
    for group in analysis["ranked_links"]:
        if group["grade"] not in RANK:
            continue
        for origin, index in group["references"]:
            r = analysis[
                {"date": "temporal_evidence", "milestone": "milestone_evidence"}[origin]
            ][index]
            if r["value"] != group["value"]:
                raise ValueError("Inconsistent evidence")
            if not r.get("cipher"):
                continue
            path = r["path"]
            role = r.get(
                "expression_role",
                "double_double" if r["expression"] == "DOUBLE DOUBLE" else "",
            )
            dd = role in ("double_double", "player_dd")
            opponent = role.startswith("opponent")
            context = role.startswith(
                ("team", "player", "first_name", "last_name", "arena")
            )
            if origin == "milestone":
                if r["milestone"] != r["current"] + 1:
                    raise ValueError("Invalid projection")
                kind = 0 if r["counter"] == "dd" else 1
                label = "DD" if kind == 0 else "partidos"
                fact = f'{r["current"]} {label} {scope_text(r,game)} → {r["milestone"]}'
                if kind == 1:
                    rank = 5
                elif not path and (dd or opponent):
                    rank = 0 if dd else 1
                elif (dd or opponent) and all(
                    step["operation"]
                    in (
                        "PRIME_INDEX",
                        "NTH_PRIME",
                        "TRIANGULAR_INDEX",
                        "NTH_TRIANGULAR",
                    )
                    for step in path
                ):
                    rank = 3
                elif context:
                    rank = 4
                else:
                    rank = 6
                value = r["milestone"]
            else:
                kind = 2
                fact = temporal(r, analysis, game)
                if not fact:
                    continue
                value = r["input_value"]
                rank = (
                    2
                    if (dd or opponent)
                    and not path
                    and not r["operation"].startswith("CONCAT")
                    else 5
                )
            if not (dd or opponent or context):
                rank = 6
            steps = []
            for s in path:
                if s["input"] != value:
                    raise ValueError("Disconnected operation")
                value = s["output"]
                steps.append(f'{s["operation"]}({s["input"]}) = {value}')
            if value != r["value"]:
                raise ValueError("Broken match")
            if steps:
                fact += " · " + " → ".join(steps)
            match = f'{r["expression"].upper()} = {value} ({r["cipher"]})'
            choices.append((rank, len(path), kind, fact, match, value))
    # Keep a single strongest correspondence per fact. A repeated value
    # can reinforce a milestone through a different domain (game or date).
    facts = {}
    used = set()
    # A direct DD target and a dated opponent milestone tell the full story.
    anchored = any(rank == 0 for rank, *_ in choices)
    timed = {value for rank, _, _, _, _, value in choices if rank == 2}
    focus = anchored and any(
        rank == 1 and value in timed for rank, _, _, _, _, value in choices
    )
    for rank, _, kind, fact, match, value in sorted(choices, key=lambda c: c[:3]):
        if focus and (rank > 2 or (rank > 0 and value not in timed)):
            continue
        if rank == 6 or (kind, value) in used or fact in facts:
            continue
        facts[fact] = (kind, match)
        used.add((kind, value))
        if len(facts) == 5:
            break
    if not facts:
        # A thematic expression may only reinforce a real DD/date convergence.
        for rank, depth, kind, fact, match, value in choices:
            if rank != 6 or kind != 0 or depth:
                continue
            dates = sorted(
                (d, f) for _, d, k, f, _, v in choices if k == 2 and value == v
            )
            if dates:
                return f"•{fact};\n•{dates[0][1]};\n{match}"
    return "\n\n".join(
        "•" + f + ";\n" + match
        for f, (kind, match) in sorted(facts.items(), key=lambda pair: pair[1][0])
    )


def presentable(row):
    return qualifies(row) and bool(
        connections(row["analysis"], row["player"]["next_game"])
    )


def message(row, stamp, tip):
    player = row["player"]
    game = player["next_game"]
    teams = [game["team"], game["opponent"]]
    if game["location"] == "AWAY":
        teams.reverse()
    evidence = connections(row["analysis"], game)
    if not qualifies(row) or not evidence:
        raise ValueError("No eligible evidence")
    return (
        f"🏀 NBA | DOUBLE DOUBLE\n\n🎯 DD SIGNAL: {row['grade']}\n{'⭐️'*stars(row)}\n\n"
        f"{teams[0]} vs {teams[1]}\n🕣 {stamp.astimezone(CITY):%H:%M} CDMX | Inicio {tip.astimezone(CITY):%H:%M}\n🏟️ {game.get('arena') or 'Recinto desconocido'}\n\n"
        f"👤 {player['full_name']}\n📊 PROBABILIDAD: {row['sports']['probability']:.2%} (si juega)\n🩺 {STATUS[row['availability']]}\n\n"
        f"🔮 GEMATRIC MATCH:\n{evidence}"
    )


def simulate():
    import hashlib, json, gzip
    from pathlib import Path
    from data import telegram_dd as tg

    meta = json.loads(tg.META.read_text())
    day = tg.now().astimezone(tg.EAST).date().isoformat()

    def digest():
        return hashlib.sha256(
            b"".join(
                p.read_bytes() for p in sorted(Path("reports/ledger").glob("*.jsonl*"))
            )
        ).hexdigest()

    before = digest()
    published = {}
    archive = Path("universal/jugadores.jsonl.gz")
    original = hashlib.file_digest(archive.open("rb"), "sha256").hexdigest()
    with gzip.open("universal/jugadores.jsonl.gz", "rt") as stream:
        for line in stream:
            r = json.loads(line)
            published[r["player"]["player_id"]] = (
                r["grade"],
                r["sports"]["probability"],
            )
    groups = tg.candidates(meta)
    rows = {}
    for group in groups.values():
        game = group[0]["player"]["next_game"]
        if game["game_date"] != day:
            continue
        tip = tg.verify(game)
        if tip and tip > tg.now():
            rows.update({key(r): r for r in group})
    for r in rows.values():
        if qualifies(r) and not presentable(r):
            print(
                "Sin ancla",
                key(r),
                [
                    g["roles"]
                    for g in r["analysis"]["ranked_links"]
                    if g["grade"] in RANK
                ],
            )
    plan = select(r for r in rows.values() if presentable(r))
    print(
        "Corte",
        day,
        "universo",
        len(published),
        "elegibles",
        len(plan["stars"]),
        "reservas",
        len(plan["reserves"]),
    )
    for k in plan["selected"]:
        r = rows[k]
        tip = tg.parse(r["player"]["next_game"]["scheduled_at"])
        print(
            "SIGNAL",
            k,
            r["player"]["full_name"],
            r["grade"],
            stars(r),
            r["sports"]["probability"],
            r["availability"],
        )
        print(message(r, tip - timedelta(minutes=20), tip))
    for r in rows.values():
        if published[r["player"]["player_id"]] != (
            r["grade"],
            r["sports"]["probability"],
        ):
            raise ValueError("Modified input")
    if before != digest():
        raise ValueError("Modified ledger")
    if original != hashlib.file_digest(archive.open("rb"), "sha256").hexdigest():
        raise ValueError("Modified roster")
    print("Captura", meta["run"], original, "sin cambios")
    print("Ledger SHA256", before, "sin cambios")


if __name__ == "__main__":
    simulate()
