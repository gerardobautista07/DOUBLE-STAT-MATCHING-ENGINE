"""Escenarios condicionales de una jornada, con evidencia anterior al partido."""
from functools import lru_cache
import argparse
import json
from engine.dates import calendar_interval
from collections import defaultdict
from datetime import date, timedelta
from engine.numbers import numeric_relations
from pathlib import Path
from data.history_queries import query_dd, HistoryCoverageError
from data.history_store import iso_date
from data.season_calendar import in_season
from engine.milestone_radar import game_alerts

from data.nba_teams import NBA_TEAMS, DIVISIONS
from engine.dates import last_anniversary, next_anniversary
from engine.gematria import calculate_gematria, normalize_text

TEAMS = {t["abbreviation"]: t for t in NBA_TEAMS}
EAST = set("ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split())
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
REG = "Regular Season"
PLAY = "Playoffs"
DD = "DOUBLE DOUBLE"


def calendar_values(day):
    m, d, y = day.month, day.day, day.year
    digits = lambda n: sum(map(int, str(n)))
    md = digits(m) + digits(d)
    total = md + digits(y)
    return {
        "día anual": day.timetuple().tm_yday,
        "restantes": (date(y, 12, 31) - day).days,
        "MMDD": m * 100 + d, "DDMM": d * 100 + m,
        "mes + día + siglo + año corto": m + d + y // 100 + y % 100,
        "DN": m + d + digits(y), "dígitos": total,
        "mes + día + año corto": m + d + y % 100,
        "dígitos sin siglo": md + digits(y % 100),
        "raíz digital": 1 + (total - 1) % 9,
    }


def interval(start, end):
    parts=calendar_interval(start,end)
    months,days,rest=parts["total_months"],parts["total_days"],parts["remaining_days"]
    result = {"días": days, "semanas completas": days // 7,
              "meses": months, "días residuales": rest}
    if months and rest:
        result["meses|días"] = int(f"{months}{rest}")
    if days >= 7 and days % 7:
        result["semanas|días"] = int(f"{days // 7}{days % 7}")
    return result


@lru_cache(maxsize=4)
def number_links(limit):
    """Relaciones exactas en ambas direcciones, sin encadenar operaciones."""
    labels={"PRIME_INDEX":"índice primo","NTH_PRIME":"primo",
            "TRIANGULAR_INDEX":"índice triangular","NTH_TRIANGULAR":"triangular"}
    links=defaultdict(list)
    for n in range(1,limit+1):
        links[n]=[(labels.get(r["operation"],r["operation"]),r["output"]) for r in numeric_relations(n)
                  if r["output"]<=limit and r["output"]!=n]
    return links


def surname(name):
    parts = name.split()
    if len(parts)>1 and parts[-1].upper().strip(".") in {"JR","SR","II","III","IV","V"}:
        return parts[-2]
    return parts[-1]


def catalog(p, day):
    name = p["player_name"]
    words = [DD, DAYS[day.weekday()], p.get("arena"), *p.get("phrases", [])]
    for label in (name, p.get("full_name", name), p.get("surname", surname(name))):
        words.extend([label, f"{label} {DD}"])
    for code in (p["team"], p["opponent"]):
        t = TEAMS[code]
        words.extend([code, t["city"], t["nickname"], t["name"], *t["aliases"]])
    unique = {}
    for w in words:
        if w and normalize_text(w):
            unique.setdefault(normalize_text(w), w)
    return {w: calculate_gematria(w) for w in unique.values()}


def summarize(p, day, *, sports=None):
    team, rival, loc = p["team"], p["opponent"], p["location"]
    phase = p.get("season_type", REG)
    if team == rival or loc not in ("HOME", "AWAY") or phase not in (REG, PLAY):
        raise ValueError("Partido inválido")
    year = day.year - (day.month < 10)
    season = p.get("season", f"{year}-{(year+1)%100:02}")
    groups = defaultdict(list)
    # Preserve observations even when venue or historical alignment is incomplete.
    gaps=set()
    active = set()
    seen = set()
    for g in sorted(p["game_history"], key=lambda row: row["game_date"]):
        dt = date.fromisoformat(g["game_date"])
        if dt >= day:
            continue
        if (g["game_id"] in seen or g["dd"] not in (0, 1)
                or g["season_type"] not in (REG, PLAY) or g["location"] not in ("HOME", "AWAY")):
            raise ValueError(f"Registro duplicado o inválido {g['game_id']}")
        seen.add(g["game_id"])
        venue = g["location"] == loc
        vs = g["opponent"] == rival
        own = g["team"] == team
        conf = g.get("opponent_conference")
        if conf is None and g["opponent"] in TEAMS:
            conf = "East" if g["opponent"] in EAST else "West"
        same = conf == ("East" if rival in EAST else "West")
        weekday = dt.weekday() == day.weekday()
        current = g["season"] == season
        month=dt.month==day.month
        division=g.get("opponent_division") or (DIVISIONS.get(g["opponent"]) if dt>=date(2004,10,1) else None)
        if not division or not DIVISIONS.get(rival):
            gaps.add("división rival")
        if not g.get("arena") or not p.get("arena"):
            gaps.add("arena")
        for attribute in ("team","season","opponent"):
            groups[f"archivo / {attribute} / {g[attribute]}"].append(g)
        for scope in dict.fromkeys(("total", g["season_type"], phase)):
            filters = {
                "mes":month,"fecha":month and dt.day==day.day,
                "mes y sede":month and venue,"día y sede":weekday and venue,
                "día y rival":weekday and vs,
                "división rival":bool(division and division==DIVISIONS.get(rival)),
                "arena":bool(p.get("arena") and p["arena"]==g.get("arena")),
                "temporada y rival y sede":current and vs and venue,
                "temporada y equipo y sede":current and own and venue,
                "temporada y duelo":current and own and vs,
                "temporada y día y sede":current and weekday and venue,
                "temporada y día y rival":current and weekday and vs,
                "temporada y mes y sede":current and month and venue,
                "carrera": True, "temporada": current,
                "HOME": g["location"] == "HOME", "AWAY": g["location"] == "AWAY",
                "rival": vs, "rival y sede": vs and venue,
                "equipo": own, "equipo y sede": own and venue,
                "conferencia rival": same, "conferencia y sede": same and venue,
                DAYS[day.weekday()]: weekday, "temporada y sede": current and venue,
                "temporada y rival": current and vs, "duelo de equipos": own and vs,
            }
            for key, matches in filters.items():
                label = f"{scope} / {key}"
                if matches and scope in ("total", g["season_type"]):
                    groups[label].append(g)
                if scope in ("total", phase) and key not in {"HOME", "AWAY"} - {loc}:
                    active.add(label)
    for scope in ("total", REG, PLAY):
        for key in ("HOME", "AWAY", "carrera", "temporada"):
            groups.setdefault(f"{scope} / {key}", [])
    if not seen:
        raise ValueError("Sin partidos anteriores verificables")
    stats = {}
    canonical={}
    for key in sorted(groups.keys() | active):
        rows = groups[key]
        hits = [g for g in rows if g["dd"]]
        stats[key] = dict(games=len(rows), dd=len(hits),
                          last_game=rows[-1]["game_date"] if rows else None,
                          last_dd=hits[-1]["game_date"] if hits else None)
        if key.split(" / ")[-1] in gaps:
            stats[key]["incomplete"]=True
        elif key in active:
            signature=tuple(g["game_id"] for g in rows)
            stats[key]["equivalent_to"]=canonical.setdefault(signature,key)
            stats[key].update(next_game=len(rows)+1, next_dd=len(hits)+1)
        if sports is not None:
            sports[key] = None
            if (p.get("coverage") in ("CERTIFIED","COUNT_RECONCILED")
                and p.get("identity_status")=="VERIFIED" and not stats[key].get("incomplete")
                and (rows or p["coverage"]=="CERTIFIED")
                and all(g.get("sports_dd") in (0,1) for g in rows)):
                converted = [g for g in rows if g["sports_dd"]]
                item = dict(stats[key],dd=len(converted),
                            last_dd=converted[-1]["game_date"] if converted else None)
                if "next_dd" in item:
                    item["next_dd"]=len(converted)+1
                sports[key]=item
    return stats, groups["total / carrera"]


def analyze(p, day):
    stats, history = summarize(p, day)
    if p.get("season_only"):
        stats = {k:v for k,v in stats.items() if not k.endswith("/ carrera")}
    words = catalog(p, day)
    dates = {"jornada": calendar_values(day)}
    for key, raw in [("cumpleaños", p.get("birth_date")), ("debut", None if p.get("season_only") else p.get("debut_date"))]:
        if raw:
            start = date.fromisoformat(raw)
            if start > day:
                raise ValueError(raw)
            dates[key] = {"MMDD": start.month*100 + start.day, **interval(start, day)}
            dates["desde aniversario " + key] = interval(last_anniversary(start, day), day)
            dates["hasta aniversario " + key] = interval(day, next_anniversary(start, day))
    events = defaultdict(list)
    for key, row in stats.items():
        if row["last_dd"]:
            events[row["last_dd"]].append(key)
    for raw, scopes in events.items():
        dates[f"último DD {raw} ({', '.join(scopes)})"] = interval(date.fromisoformat(raw), day)
    last = stats["total / duelo de equipos"]["last_game"]
    if last:
        dates["último duelo jugado " + last] = interval(date.fromisoformat(last), day)
    if p.get("last_meeting"):
        meeting = date.fromisoformat(p["last_meeting"])
        if meeting >= day:
            raise ValueError("El último encuentro debe ser anterior")
        dates["último encuentro de equipos"] = interval(meeting, day)

    evidence = defaultdict(lambda: defaultdict(list))
    for word, codes in words.items():
        for code, value in codes.items():
            evidence[value]["gematria"].append(f"{word} ({code})")
    for label, values in dates.items():
        for unit, value in values.items():
            if unit not in ("días residuales", "meses"):
                evidence[value]["fecha"].append(f"{label} · {unit}")
    anchors = defaultdict(list)
    for key, row in stats.items():
        for field in ("games", "next_game", "dd"):
            if field in row:
                evidence[row[field]][field].append(key)
        if "next_dd" in row:
            anchors[row["next_dd"]].append(key)
    links = number_links(max(20000, max(evidence), max(anchors)))
    scenarios = []
    for n, scopes in anchors.items():
        matches = []
        for relation, value in [("igual", n), *links[n]]:
            if value < 10 or n < 10 or value not in evidence:
                continue
            facts = evidence[value]
            if "gematria" in facts or (relation == "igual" and "fecha" in facts):
                matches.append(dict(relation=relation, value=value, evidence=dict(facts)))
        if matches:
            scenarios.append(dict(next_dd=n, scopes=scopes, matches=matches))
    # Agrupar por número evita contar varias veces los mismos partidos.
    context = []
    for n, facts in sorted(evidence.items()):
        if n < 10 or not (facts.keys() - {"gematria"}):
            continue
        if "gematria" in facts:
            context.append(dict(value=n, evidence=dict(facts)))
        if "next_game" in facts or "fecha" in facts:
            for relation, target in links[n]:
                if target >= 10 and "gematria" in evidence.get(target, {}):
                    context.append(dict(value=n, evidence=dict(facts), relation=relation,
                                        target=target, support=dict(evidence[target])))
    recent = history[-20:]
    rate = sum(g["dd"] for g in recent) / len(recent)
    highlights = []
    for scenario in scenarios:
        n = scenario["next_dd"]
        # Solo unir apoyos que comparten el mismo valor o un cifrado de DOUBLE DOUBLE.
        for match in scenario["matches"]:
            facts = match["evidence"]
            codes = facts.get("gematria", [])
            core = [c for c in codes if c.startswith(DD + " (")]
            if not core and not (codes and "fecha" in facts):
                continue
            scope = next((k for k in scenario["scopes"] if k.startswith("total")), scenario["scopes"][0])
            line = f'Si logra un DD, pasaría de {n-1} a {n} ({scope}).'
            if match["relation"] != "igual":
                line += f' {match["relation"]} de {n} = {match["value"]}.'
            line += f' {match["value"]} = {(core or codes)[0]}.'
            if "fecha" in facts:
                ref = facts["fecha"][0]
                if ref == "desde aniversario cumpleaños · días":
                    line += f" Han pasado {match['value']} días desde su último cumpleaños."
                else:
                    line += f" Referencia temporal — {ref}."
            highlights.append(line)
    return dict(highlights=highlights, player=p["player_name"], team=p["team"], opponent=p["opponent"],
                location=p["location"], recent_rate=rate, sample=len(recent),
                alerts=[f"Próximo partido 666 ({key})" for key,item in stats.items()
                        if item.get("next_game")==666 and p.get("coverage","COUNT_RECONCILED") in ("COUNT_RECONCILED","CERTIFIED")],
                scenarios=scenarios, context=context, stats=stats, dates=dates, gematria=words)


def slate(payload):
    day = date.fromisoformat(payload["date"])
    results = []
    for p in payload["players"]:
        if "game_history" not in p:
            from data.nba_source import fetch_player_complete_data
            source = fetch_player_complete_data(p["player_id"], (day-timedelta(days=1)).isoformat(),
                                                p["opponent"], "Both")
            p = {**source, "season_type": REG, **p}
        results.append(analyze(p, day))
    return {"date": day.isoformat(), "players": sorted(results, key=lambda r: -r["recent_rate"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    print(json.dumps(slate(json.loads(args.file.read_text())), ensure_ascii=False, indent=2))


def historical_dd(db, candidate_key, snapshot, *, evidence=False, phrases=()):
    """Devuelve evidencia y contadores sin atribuir rango de carrera a datos parciales."""
    from data.history_queries import historical_input

    p = historical_input(db, candidate_key, snapshot)
    fixture = p["next_game"]
    data = {k: v for k, v in p.items() if k != "game_history"}
    data.update(observed=None, certified=None, sports_observed=None,
                dd_definitions={"historical":"2+ of PTS REB AST STL BLK >= 10",
                                "sports":"2+ of PTS REB AST >= 10"})
    if not p["game_history"]:
        return data
    if not fixture:
        # Sin partido programado no hay hito aplicable. Mantener los recuentos observados.
        rows = p["game_history"]
        groups = {"total / carrera": rows}
        for field, value in (
            ("location", "HOME"),
            ("location", "AWAY"),
            ("team", p["team"]),
            ("season_type", REG),
            ("season_type", PLAY),
        ):
            groups[field + " / " + str(value)] = [g for g in rows if g[field] == value]
        data["observed"] = {
            key: (
                dict(
                    games=len(group),
                    dd=sum(g["dd"] for g in group),
                    last_dd=next(
                        (g["game_date"] for g in reversed(group) if g["dd"]), None
                    ),
                )
                if group
                else None
            )
            for key, group in groups.items()
        }
        return data
    if evidence:
        from engine.symbolic_catalog import SYMBOLIC_REFERENCES

        p["phrases"] = [*SYMBOLIC_REFERENCES.values(), *phrases]
        if p["coverage"] in ("CERTIFIED", "COUNT_RECONCILED"):
            data["evidence"] = analyze(p, date.fromisoformat(fixture["game_date"]))
    data["sports_observed"]={}
    stats, _ = summarize(p, date.fromisoformat(fixture["game_date"]), sports=data["sports_observed"])
    for key, item in stats.items():
        if p["coverage"] not in ("CERTIFIED", "COUNT_RECONCILED"):
            item.pop("next_dd", None)
            item.pop("next_game", None)
        if item.get("incomplete") or (not item["games"] and p["coverage"] != "CERTIFIED"):
            stats[key] = None
    data["observed"] = stats
    if p["coverage"] == "CERTIFIED":
        data["certified"] = stats
    if "evidence" in data:
        from data.decoder_adapter import payload
        from engine.decoder import decode_game
        data["evidence"]["decoded"]=decode_game(player_id=candidate_key,**payload(data,phrases))
    return data


def conditional_outcomes(games, dd, applies):
    if type(games) is not int or type(dd) is not int or not 0 <= dd <= games:
        raise ValueError("Invalid counters")
    return {
        outcome: dict(
            games=games + int(applies and outcome != "DNP"),
            dd=dd + int(applies and outcome == "PLAYS_DD"),
        )
        for outcome in ("DNP", "PLAYS_NO_DD", "PLAYS_DD")
    }


def validate_context(context, cutoff):
    day = date.fromisoformat(iso_date(context["game_date"]))
    # Daily pilot: no same-day results and no missing intervening days.
    if day - timedelta(days=1) != date.fromisoformat(iso_date(cutoff)):
        raise ValueError(
            "Scenario requires the previous Eastern calendar day as cutoff."
        )
    if not in_season(day, context["season_end"], context["season_type"]):
        raise ValueError("Scenario season/date mismatch.")
    if context["location"] not in ("HOME", "AWAY"):
        raise ValueError("Unknown location.")
    for key in ("team_id", "opponent_id"):
        if not isinstance(context[key], str) or not context[key].strip():
            raise ValueError("Missing team ID.")
    if context["team_id"] == context["opponent_id"]:
        raise ValueError("Team and opponent must differ.")
    return day


def project_query(result, context):
    """Project three counterfactuals from an explicit statistical query."""
    day = validate_context(context, result["cutoff"])
    if result["coverage_status"] != "COUNT_RECONCILED":
        raise HistoryCoverageError("Unreconciled scope.")
    games, dd = result["games"], result["dd"]
    if type(games) is not int or type(dd) is not int or not 0 <= dd <= games:
        raise ValueError("Invalid counters.")
    scope = result["scope"]
    applies = (
        context["season_end"] in scope["seasons"]
        and context["season_type"] in scope["season_types"]
    )
    for field in ("team_id", "opponent_id", "location"):
        applies = applies and (
            scope[field] is None or str(scope[field]) == context[field]
        )
    applies = applies and (
        scope["weekday"] is None or scope["weekday"] == DAYS[day.weekday()]
    )
    applies = applies and (scope["month"] is None or scope["month"] == day.month)
    # Query's default end_date is the cutoff, not an intended permanent bound.
    # A custom historical end before cutoff makes the scope fixed in the past.
    applies = applies and (scope["end_date"] == result["cutoff"])
    applies = applies and (
        scope["start_date"] is None or scope["start_date"] <= day.isoformat()
    )
    return {
        "scope": scope,
        "coverage_status": result["coverage_status"],
        "applies": bool(applies),
        "current": {"games": games, "dd": dd},
        "last_dd_date": result["last_dd_date"],
        "last_game_date": result["last_game_date"],
        "outcomes": conditional_outcomes(games, dd, applies),
    }


def direct_dd_matches(projection, expressions):
    """Exact equality on the conditional +1 DD; no matches from static counters."""
    if not projection["applies"]:
        return []
    milestone = projection["outcomes"]["PLAYS_DD"]["dd"]
    results = []
    for role, phrase in expressions.items():
        if not isinstance(phrase, str) or not normalize_text(phrase):
            raise ValueError("Empty expression.")
        for cipher, value in calculate_gematria(phrase).items():
            if value == milestone:
                results.append(
                    {
                        "operation": "EXACT_EQUALITY",
                        "value": value,
                        "expression_role": role,
                        "expression": phrase,
                        "cipher": cipher,
                        "condition": "PLAYS_DD",
                    }
                )
    return results


def evaluate_scope(
    db, aid, context, cutoff, seasons, season_types, *, expressions=None, **filters
):
    """Public entrypoint. Never accept raw partial counters in place of query_dd."""
    validate_context(context, cutoff)
    try:
        result = query_dd(db, aid, seasons, season_types, cutoff, **filters)
    except HistoryCoverageError as error:
        return {
            "status": "PENDING_COVERAGE",
            "reason": str(error),
            "projection": None,
            "matches": [],
        }
    projected = project_query(result, context)
    references = {"double_double": "DOUBLE DOUBLE", **(expressions or {})}
    references["double_double"] = "DOUBLE DOUBLE"
    return {
        "status": "COUNT_RECONCILED",
        "projection": projected,
        "alerts_666": game_alerts([projected]),
        "matches": direct_dd_matches(projected, references),
    }
