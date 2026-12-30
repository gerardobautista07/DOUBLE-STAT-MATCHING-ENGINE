"""Prueba piloto ESPN. Exporta auditoría solo si se solicita; no usa NBA Stats."""

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from data.season_calendar import in_season


WEB_BASE = (
    "https://site.web.api.espn.com/apis/common/v3/"
    "sports/basketball/nba"
)
SITE_BASE = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)
TIMEOUT = 30
CUTOFF = date(2026, 12, 29)
ET = ZoneInfo("America/New_York")
CASES = (
    ("Josh Giddey", "4871145", 2022),
    ("Josh Giddey", "4871145", 2024),
    ("Josh Giddey", "4871145", 2025),
    ("Josh Giddey", "4871145", 2027),
    ("LeBron James", "1966", 2004),
    ("LeBron James", "1966", 2018),
    ("LeBron James", "1966", 2027),
)
REFERENCE_EVENT = "401910211"
REFERENCE_PLAYER = "4871145"
REQUIRED = ("PTS", "REB", "AST")

# Referencias externas fijas solo para conciliar muestras cerradas.
# No son una fuente operativa ni un certificado de todos los eventos o DD.
EXPECTED_GAMES = {
    ("4871145", 2022): {
        "REGULAR": (54, "https://www.basketball-reference.com/players/g/giddejo01.html"),
    },
    ("4871145", 2024): {
        "REGULAR": (80, "https://www.basketball-reference.com/players/g/giddejo01.html"),
        "PLAYOFFS": (10, "https://www.statmuse.com/nba/ask/josh-giddey-stats-in-the-2024-playoffs"),
    },
    ("4871145", 2025): {
        "REGULAR": (70, "https://www.basketball.com.au/news/josh-giddey-chicago-bulls-rebuild-tiago-splitter-caleb-wilson"),
    },
    ("1966", 2004): {
        "REGULAR": (79, "https://www.basketball-reference.com/tools/share.fcgi?id=nFXjH"),
    },
    ("1966", 2018): {
        "REGULAR": (82, "https://www.basketball-reference.com/tools/share.fcgi?id=nFXjH"),
        "PLAYOFFS": (22, "https://www.statmuse.com/nba/ask/lebron-james-2018-playoffs-statlines"),
    },
}


def fetch_json(url, params):
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "DD-Engine-Pilot/1.0"},
    )
    with urlopen(request, timeout=TIMEOUT) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError("Respuesta ESPN no es un objeto JSON.")
    return data


def dd_from_stats(labels, values):
    if any(labels.count(field) != 1 for field in REQUIRED):
        raise ValueError(f"Columnas DD ausentes o ambiguas: {labels}")
    if not isinstance(values, list) or len(values) != len(labels):
        raise ValueError("Fila estadistica incompleta.")
    numbers = []
    for field in REQUIRED:
        raw = str(values[labels.index(field)]).strip()
        if not re.fullmatch(r"\d+", raw):
            raise ValueError(f"Valor invalido en {field}.")
        numbers.append(int(raw))
    return int(sum(value >= 10 for value in numbers) >= 2)


def game_date_et(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Fecha de partido ausente.")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Timestamp sin zona horaria.")
    return timestamp.astimezone(ET).date()


def location_from(meta):
    value = str(meta.get("homeAway") or meta.get("atVs") or "").strip().lower()
    if value in ("home", "vs", "vs."):
        return "HOME"
    if value in ("away", "at", "@"):
        return "AWAY"
    raise ValueError(f"Localia no reconocida: {value!r}")


def parse_history(payload, season_end, cutoff=CUTOFF):
    labels = payload.get("labels", [])
    if any(labels.count(field) != 1 for field in REQUIRED):
        raise ValueError(f"Faltan columnas DD: {labels}")
    metadata = payload.get("events")
    types = payload.get("seasonTypes")
    if not isinstance(metadata, dict) or not isinstance(types, list):
        raise ValueError(f"Esquema ESPN inesperado: {sorted(payload)}")

    start = season_end - 1
    expected = re.compile(rf"\b{start}\s*[-–]\s*(?:{season_end}|{season_end % 100:02d})\b")
    records = {}
    skipped = Counter()
    recognized = 0

    for block in types:
        label = str(block.get("displayName") or block.get("name") or "")
        lower = label.lower()
        if any(marker in lower for marker in ("play-in", "play in", "preseason", "all-star", "all star", "exhibition")):
            skipped[f"tipo excluido: {label}"] += 1
            continue
        if "regular season" in lower:
            competition = "REGULAR"
        elif "postseason" in lower or "playoff" in lower:
            competition = "PLAYOFFS"
        else:
            skipped[f"tipo excluido: {label or 'desconocido'}"] += 1
            continue
        if not expected.search(label):
            raise ValueError(
                f"Temporada solicitada {start}-{season_end}, ESPN devolvio {label!r}."
            )
        recognized += 1

        for category in block.get("categories", []):
            for row in category.get("events", []):
                event_id = str(row.get("eventId") or "")
                if not event_id or event_id not in metadata:
                    raise ValueError("Evento sin ID o sin metadatos.")
                meta = metadata[event_id]
                game_date = game_date_et(meta.get("gameDate"))
                if game_date > cutoff:
                    skipped["posterior al corte"] += 1
                    continue
                if not in_season(game_date, season_end, competition):
                    raise ValueError(f"Fecha fuera de temporada: {event_id} {game_date}")
                if (row.get("didNotPlay") is True or
                    meta.get("didNotPlay") is True or row.get("played") is False or
                    meta.get("played") is False):
                    skipped["DNP explicito"] += 1
                    continue
                if meta.get("gameProcessed") is False or row.get("gameProcessed") is False:
                    raise ValueError(f"Partido anterior al corte sin procesar: {event_id}")

                # No atribuir play-in a playoffs si ESPN lo identifica.
                notes = " ".join(str(meta.get(key) or "") for key in ("eventNote", "seasonTypeName"))
                if "play-in" in notes.lower() or "play in" in notes.lower():
                    skipped["play-in explicito"] += 1
                    continue

                opponent = meta.get("opponent") or {}
                opponent_id = str(opponent.get("id") or "")
                if not opponent_id:
                    raise ValueError(f"Rival sin ID ESPN: {event_id}")

                record = {
                    "event_id": event_id,
                    "game_date": game_date.isoformat(),
                    "season_type": competition,
                    "opponent_id": opponent_id,
                    "opponent": opponent.get("abbreviation") or opponent.get("displayName"),
                    "location": location_from(meta),
                    "dd": dd_from_stats(labels, row.get("stats")),
                }
                if event_id in records:
                    if record != records[event_id]:
                        raise ValueError(f"Evento duplicado con datos distintos: {event_id}")
                    raise ValueError(f"Evento duplicado: {event_id}")
                records[event_id] = record

    if not recognized or not records:
        raise ValueError("No se recuperaron partidos regulares/playoffs de la temporada solicitada.")
    return sorted(records.values(), key=lambda row: (row["game_date"], row["event_id"])), skipped


def reconcile_game_counts(history, expected):
    observed = Counter(row["season_type"] for row in history)
    for competition, (count, source) in expected.items():
        actual = observed[competition]
        print(f"CONCILIACION {competition}: recuperados={actual} esperados={count} fuente={source}")
        if actual != count:
            raise ValueError(
                f"Cobertura inconsistente {competition}: {actual} != {count}"
            )



def season_identity(season):
    """Extrae año y tipo de temporada sin inferirlos a partir de la fecha."""
    if not isinstance(season, dict):
        raise ValueError("Temporada ESPN sin metadatos.")
    kind = season.get("type")
    if isinstance(kind, dict):
        kind = kind.get("type") or kind.get("id")
    return str(season.get("year") or ""), str(kind or "")


def event_context(event_id, competition, team_id):
    """Contexto verificable de un encuentro finalizado, desde ESPN."""
    if competition.get("id") is not None and str(competition["id"]) != event_id:
        raise ValueError(f"ID de competición inconsistente: {event_id}")
    status = competition.get("status", {}).get("type", {})
    if status.get("completed") is not True:
        raise ValueError(f"Partido no finalizado: {event_id}")
    if status.get("name") and status["name"] not in ("STATUS_FINAL", "STATUS_FINAL_OVERTIME"):
        raise ValueError(f"Estado no final: {event_id}: {status['name']}")
    competitors = competition.get("competitors", [])
    if len(competitors) != 2:
        raise ValueError(f"Equipos incompletos: {event_id}")
    by_id = {}
    for entry in competitors:
        team = entry.get("team") or {}
        key = str(team.get("id") or entry.get("id") or "")
        if not key or key in by_id:
            raise ValueError(f"ID de equipo ausente o duplicado: {event_id}")
        by_id[key] = entry
    if team_id not in by_id:
        raise ValueError(f"Equipo histórico ausente: {event_id}")
    own = by_id[team_id]
    opponent_id = next(key for key in by_id if key != team_id)
    rival = by_id[opponent_id]
    location = location_from(own)
    if location_from(rival) == location:
        raise ValueError(f"Localía contradictoria: {event_id}")
    opponent = rival.get("team") or {}
    timestamp = competition.get("date")
    return {
        "event_id": event_id,
        "game_date": game_date_et(timestamp).isoformat(),
        "game_timestamp": timestamp,
        "season_type": "REGULAR",
        "team_id": team_id,
        "opponent_id": opponent_id,
        "opponent": opponent.get("abbreviation") or opponent.get("displayName"),
        "location": location,
    }


def parse_regular_schedule(payload, team_id, season_end, cutoff, expected_count):
    """Exige un calendario completo, regular y finalizado para una temporada cerrada."""
    team_id = str(team_id)
    if str((payload.get("team") or {}).get("id") or "") != team_id:
        raise ValueError("El calendario no identifica al equipo solicitado.")
    root_year, root_kind = season_identity(payload.get("season"))
    separate = payload.get("seasonType") or {}
    separate_kind = str(separate.get("type") or separate.get("id") or "") if isinstance(separate, dict) else str(separate)
    if root_year != str(season_end):
        raise ValueError(f"Calendario de año incorrecto: {payload.get('season')!r}")
    if root_kind and separate_kind and root_kind != separate_kind:
        raise ValueError("Tipos de temporada contradictorios en calendario.")
    root_kind = root_kind or separate_kind
    print(f"METADATOS CALENDARIO: season={payload.get('season')!r}, seasonType={payload.get('seasonType')!r}", flush=True)
    events = payload.get("events")
    if not isinstance(events, list):
        raise ValueError("Calendario sin eventos.")
    schedule = {}
    for event in events:
        event_id = str(event.get("id") or "")
        if not event_id or event_id in schedule:
            raise ValueError("ID de evento ausente o duplicado en calendario.")
        event_season = event.get("season") or {}
        event_year, event_kind = season_identity(event_season)
        separate = event.get("seasonType") or {}
        separate_kind = str(separate.get("type") or separate.get("id") or "") if isinstance(separate, dict) else str(separate)
        if event_kind and separate_kind and event_kind != separate_kind:
            raise ValueError(f"Tipos contradictorios para evento: {event_id}")
        event_kind = event_kind or separate_kind
        if event_year and event_year != str(season_end):
            raise ValueError(f"Evento de otro año: {event_id}")
        if event_kind and event_kind != "2":
            continue
        if (event_kind or root_kind) != "2":
            raise ValueError(f"No se acredita temporada regular: {event_id}; season={event_season!r} seasonType={separate!r}")
        competitions = event.get("competitions", [])
        if len(competitions) != 1:
            raise ValueError(f"Competición ambigua: {event_id}")
        competition = dict(competitions[0])
        competition.setdefault("date", event.get("date"))
        context = event_context(event_id, competition, team_id)
        day = date.fromisoformat(context["game_date"])
        if day > cutoff or not in_season(day, season_end, "REGULAR"):
            raise ValueError(f"Evento fuera del corte: {event_id}")
        schedule[event_id] = context
    if len(schedule) != expected_count:
        raise ValueError(f"Calendario incompleto: {len(schedule)} != {expected_count}")
    return schedule


def verify_event_context(actual, expected):
    for field in ("event_id", "game_date", "season_type", "opponent_id", "location"):
        if actual.get(field) != expected.get(field):
            raise ValueError(f"Conflicto de {field} en evento {expected['event_id']}")
    if "team_id" in actual and actual["team_id"] != expected["team_id"]:
        raise ValueError(f"Conflicto de equipo en evento {expected['event_id']}")


def recover_boxscore(summary, context, athlete_id, season_end):
    """Verifica identidad, competición y presencia; nunca supone que ausente es DNP."""
    event_id = context["event_id"]
    header = summary.get("header") or {}
    if str(header.get("id") or "") != event_id:
        raise ValueError(f"Box Score de otro evento: {event_id}")
    year, kind = season_identity(header.get("season"))
    separate = header.get("seasonType") or {}
    separate_kind = str(separate.get("type") or separate.get("id") or "") if isinstance(separate, dict) else str(separate)
    if (kind and separate_kind and kind != separate_kind) or (year, kind or separate_kind) != (str(season_end), "2"):
        raise ValueError(f"Box Score de otra temporada: {event_id}; season={header.get('season')!r} seasonType={separate!r}")
    competitions = header.get("competitions", [])
    if len(competitions) != 1:
        raise ValueError(f"Box Score sin competición única: {event_id}")
    actual = event_context(event_id, competitions[0], context["team_id"])
    verify_event_context(actual, context)
    teams = summary.get("boxscore", {}).get("players", [])
    ids = [str((team.get("team") or {}).get("id") or "") for team in teams]
    if len(ids) != 2 or set(ids) != {context["team_id"], context["opponent_id"]}:
        raise ValueError(f"Box Score sin los dos equipos esperados: {event_id}")
    matches = []
    for team, team_id in zip(teams, ids):
        for group in team.get("statistics", []):
            labels = group.get("labels", [])
            if not all(field in labels for field in REQUIRED):
                continue
            for row in group.get("athletes", []):
                if str(row.get("athlete", {}).get("id") or "") == str(athlete_id):
                    matches.append((team_id, labels, row))
    if len(matches) != 1:
        raise ValueError(f"Jugador ausente o duplicado en Box Score: {event_id}")
    team_id, labels, row = matches[0]
    if team_id != context["team_id"]:
        raise ValueError(f"Jugador en equipo inesperado: {event_id}")
    if row.get("didNotPlay") is True or row.get("played") is False:
        raise ValueError(f"DNP explícito; no se puede completar como partido jugado: {event_id}")
    return {
        **context,
        "season_end": season_end,
        "espn_player_id": str(athlete_id),
        "dd": dd_from_stats(labels, row.get("stats")),
        "source": "ESPN_BOXSCORE",
    }


def reconcile_full_team_season(history, schedule, athlete_id, season_end, fetch_summary):
    """Solo para un jugador documentado con todos los partidos de ese equipo.

    No generalizar a jugadores con lesiones o traspasos sin verificar participación.
    """
    known = {}
    other = []
    for record in history:
        event_id = record["event_id"]
        if record["season_type"] != "REGULAR":
            if event_id in schedule:
                raise ValueError(f"Evento regular clasificado como otro tipo: {event_id}")
            other.append(record)
            continue
        if event_id not in schedule or event_id in known:
            raise ValueError(f"Evento del historial no conciliable: {event_id}")
        context = schedule[event_id]
        verify_event_context(record, context)
        known[event_id] = {
            **record, **context, "source": "ESPN_GAMELOG",
            "season_end": season_end, "espn_player_id": str(athlete_id),
        }
    missing = sorted(set(schedule) - set(known), key=lambda key: (schedule[key]["game_date"], key))
    print(f"CALENDARIO: {len(schedule)} eventos; historial: {len(known)}; faltantes: {len(missing)}")
    recovered = []
    for event_id in missing:
        row = recover_boxscore(fetch_summary(event_id), schedule[event_id], athlete_id, season_end)
        recovered.append(row)
        known[event_id] = row
        print(f"RECUPERADO: {event_id} | {row['game_date']} | rival={row['opponent']} | {row['location']} | DD={row['dd']}", flush=True)
    result = sorted([*known.values(), *other], key=lambda row: (row["game_date"], row["event_id"]))
    if len({row["event_id"] for row in result}) != len(result):
        raise ValueError("Eventos duplicados después de recuperación.")
    return result, recovered



def collect_regular_scoreboard(team_id, season_end, start, end, expected_count, fetch_page, window_days=7):
    """Calendario alternativo por fechas; no acepta respuestas de otro año."""
    schedule = {}
    current = start
    while current <= end:
        last = min(end, current + timedelta(days=window_days - 1))
        payload = fetch_page(current, last)
        events = payload.get("events")
        if not isinstance(events, list) or len(events) >= 100:
            raise ValueError(f"Marcador incompleto o saturado: {current} a {last}")
        for event in events:
            event_id = str(event.get("id") or "")
            year, kind = season_identity(event.get("season"))
            if year != str(season_end) or not kind:
                raise ValueError(f"Marcador sin temporada correcta: {event_id}")
            if kind != "2":
                continue
            timestamp = event.get("date")
            event_day = game_date_et(timestamp)
            # ESPN puede agrupar por fecha UTC, mientras el proyecto usa Eastern.
            utc_day = date.fromisoformat(timestamp[:10])
            if not (current <= event_day <= last or current <= utc_day <= last):
                raise ValueError(f"Marcador devolvió fecha ajena al rango: {event_id} {event_day}; consulta={current}..{last}; timestamp={timestamp}")
            if not start <= event_day <= end:
                continue
            competitions = event.get("competitions", [])
            if len(competitions) != 1:
                raise ValueError(f"Evento sin competición única: {event_id}")
            competition = dict(competitions[0])
            ids = {str((entry.get("team") or {}).get("id") or entry.get("id") or "")
                   for entry in competition.get("competitors", [])}
            if team_id not in ids:
                continue
            if not event_id:
                raise ValueError("Evento del equipo sin ID.")
            competition.setdefault("date", event.get("date"))
            competition.setdefault("status", event.get("status"))
            context = event_context(event_id, competition, team_id)
            if context["game_date"] != event_day.isoformat():
                raise ValueError(f"Fechas contradictorias: {event_id}")
            if event_id in schedule and schedule[event_id] != context:
                raise ValueError(f"Evento duplicado con contexto distinto: {event_id}")
            schedule[event_id] = context
        current = last + timedelta(days=1)
    if len(schedule) != expected_count:
        raise ValueError(f"Calendario por marcador incompleto: {len(schedule)} != {expected_count}")
    return schedule


def historical_cleveland_schedule():
    # Ventana oficial NBA: https://www.nba.com/news/nba-2017-18-game-broadcast-schedules
    # Los encuentros de otras competiciones quedan excluidos por metadatos.
    def fetch_page(start, end):
        time.sleep(0.6)
        dates = start.strftime("%Y%m%d")
        if end != start:
            dates += "-" + end.strftime("%Y%m%d")
        return fetch_json(f"{SITE_BASE}/scoreboard", {"dates": dates, "limit": 100})
    start, end = date(2017, 10, 17), date(2018, 4, 12)
    try:
        return collect_regular_scoreboard("5", 2018, start, end, 82, fetch_page)
    except HTTPError as error:
        if error.code not in (400, 404, 422):
            raise
        print(f"Rango semanal no admitido: HTTP {error.code}; se consultará por día.", flush=True)
    except ValueError as error:
        print(f"Rango semanal no conciliado: {error}; se consultará por día.", flush=True)
    return collect_regular_scoreboard("5", 2018, start, end, 82, fetch_page, window_days=1)



def context_key(row):
    """Clave de comparación diagnóstica; no modifica ni fusiona IDs."""
    return (row["game_date"], row["opponent_id"], row["location"], row["season_type"])


def audit_rebuilt_history(original, rebuilt):
    """Compara gamelog con Box Score, sin usar coincidencias para inventar registros."""
    log_index = {row["event_id"]: row for row in original}
    box_index = {row["event_id"]: row for row in rebuilt}
    if len(log_index) != len(original) or len(box_index) != len(rebuilt):
        raise ValueError("IDs duplicados en comparación.")
    context_index = {}
    for row in rebuilt:
        context_index.setdefault(context_key(row), []).append(row)
    matched_boxes = set()
    issues = []
    exact = 0
    context_only = 0
    for row in original:
        event_id = row["event_id"]
        candidate = box_index.get(event_id)
        if candidate is not None:
            if context_key(row) != context_key(candidate):
                issues.append({"kind": "ID_CONTEXT_CONFLICT", "gamelog": row, "boxscore": candidate})
                continue
            match_kind = "EXACT_ID"
        else:
            candidates = context_index.get(context_key(row), [])
            if len(candidates) != 1:
                issues.append({"kind": "UNMATCHED_GAMELOG", "gamelog": row})
                continue
            candidate = candidates[0]
            match_kind = "CONTEXT_ONLY"
        if candidate["event_id"] in matched_boxes:
            issues.append({"kind": "MULTIPLE_GAMELOG_ROWS", "gamelog": row, "boxscore": candidate})
            continue
        matched_boxes.add(candidate["event_id"])
        if match_kind == "EXACT_ID":
            exact += 1
        else:
            context_only += 1
            issues.append({"kind": "DIFFERENT_EVENT_ID", "gamelog": row, "boxscore": candidate})
        if row["dd"] != candidate["dd"]:
            issues.append({"kind": "DD_CONFLICT", "gamelog": row, "boxscore": candidate})
    box_only = [row for row in rebuilt if row["event_id"] not in matched_boxes]
    return {"gamelog_games": len(original), "boxscore_games": len(rebuilt),
            "exact_id_and_context": exact, "context_only": context_only,
            "boxscore_only": box_only, "issues": issues}


def rebuild_regular_from_boxscores(schedule, athlete_id, season_end, fetch_summary):
    """Reconstruye la temporada sin depender del gamelog individual.

    Exclusivo de un jugador con participación acreditada en todos los partidos
    del calendario. Un DNP o dato faltante es error, jamás DD=0 supuesto.
    """
    ordered = sorted(schedule.values(), key=lambda row: (row["game_date"], row["event_id"]))
    if len({row["game_date"] for row in ordered}) != len(ordered):
        raise ValueError("Más de un encuentro del equipo en la misma fecha: revisión necesaria.")
    rows = []
    errors = []
    for index, context in enumerate(ordered, 1):
        event_id = context["event_id"]
        try:
            row = recover_boxscore(fetch_summary(event_id), context, athlete_id, season_end)
            rows.append(row)
            print(f"BOX {index}/{len(ordered)}: {event_id} | {row['game_date']} | "
                  f"rival={row['opponent']} | {row['location']} | DD={row['dd']}", flush=True)
        except (ValueError, KeyError, TypeError, HTTPError) as error:
            # Un 429/5xx no se debe convertir en cientos de intentos.
            if isinstance(error, HTTPError) and error.code not in (400, 404, 422):
                raise
            errors.append({"event_id": event_id, "game_date": context["game_date"], "error": str(error)})
            print(f"BOX ERROR {index}/{len(ordered)}: {event_id}: {error}", flush=True)
    return rows, errors


def write_pilot_json(directory, filename, payload):
    """Artefacto de auditoría explícito; nunca modifica datos del repositorio."""
    if directory is None:
        return
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / filename
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)


def repair_lebron_2018(records, output_dir=None):
    # Caso piloto documentado: 82 partidos con Cleveland, único equipo esa temporada.
    # No se hardcodean IDs de partidos ni resultados.
    team_id = "5"
    try:
        schedule = parse_regular_schedule(
            fetch_json(f"{SITE_BASE}/teams/{team_id}/schedule", {"season": 2018, "seasontype": 2}),
            team_id, 2018, CUTOFF, 82,
        )
    except ValueError as error:
        print(f"Calendario de equipo no conciliado: {error}; alternativa por fechas.", flush=True)
        schedule = historical_cleveland_schedule()
    def fetch_summary(event_id):
        time.sleep(0.6)
        return fetch_json(f"{SITE_BASE}/summary", {"event": event_id})
    print(f"CALENDARIO CLEVELAND VERIFICADO: {len(schedule)} eventos únicos.", flush=True)
    write_pilot_json(output_dir, "cleveland-2018-schedule.json", list(schedule.values()))
    regular = [row for row in records if row["season_type"] == "REGULAR"]
    rebuilt, errors = rebuild_regular_from_boxscores(schedule, "1966", 2018, fetch_summary)
    audit = audit_rebuilt_history(regular, rebuilt)
    write_pilot_json(output_dir, "lebron-2018-audit.json", {
        "expected_games": 82, "schedule_games": len(schedule), "verified_boxscores": len(rebuilt),
        "errors": errors, "comparison": audit,
    })
    print(f"RECONSTRUCCION BOX SCORE: {len(rebuilt)}/82, errores={len(errors)}", flush=True)
    print(f"COMPARACION: gamelog={len(regular)}, ID+contexto={audit['exact_id_and_context']}, "
          f"contexto sin ID igual={audit['context_only']}, sin equivalente={len(audit['boxscore_only'])}, "
          f"discrepancias={len(audit['issues'])}", flush=True)
    for row in audit["boxscore_only"]:
        print(f"BOX SIN EQUIVALENTE: {row['event_id']} | {row['game_date']} | "
              f"{row['opponent']} | {row['location']} | DD={row['dd']}", flush=True)
    for issue in audit["issues"]:
        log = issue["gamelog"]
        box = issue.get("boxscore") or {}
        print(f"DISCREPANCIA {issue['kind']}: log={log['event_id']} {log['game_date']} "
              f"vs box={box.get('event_id')} {box.get('game_date')}", flush=True)
    if errors or len(rebuilt) != 82:
        raise ValueError("Reconstrucción de temporada incompleta; no se exportan totales.")
    # Los Box Scores son la fuente de los 82 registros; los IDs del gamelog no se copian.
    # La comparación es diagnóstica, no una declaración de equivalencia de identificadores.
    write_pilot_json(output_dir, "lebron-2018-regular-verified.json", {
        "espn_player_id": "1966", "season_end": 2018, "season_type": "REGULAR",
        "cutoff": CUTOFF.isoformat(), "expected_games": 82,
        "reference": EXPECTED_GAMES[("1966", 2018)]["REGULAR"][1],
        "definition": "PTS_REB_AST_2_OF_3", "records": rebuilt,
    })
    others = [row for row in records if row["season_type"] != "REGULAR"]
    result = sorted([*rebuilt, *others], key=lambda row: (row["game_date"], row["event_id"]))
    if len({row["event_id"] for row in result}) != len(result):
        raise ValueError("Solapamiento de IDs entre regular y playoffs.")
    return result


def check_reference_boxscore(history):
    match = [row for row in history if row["event_id"] == REFERENCE_EVENT]
    if len(match) != 1:
        raise ValueError("El partido de referencia no aparece una sola vez en el historial.")
    log = match[0]
    if log["game_date"] != CUTOFF.isoformat() or log["location"] != "AWAY" or log["dd"] != 1:
        raise ValueError(f"El historial contradice la referencia CDN: {log}")
    summary = fetch_json(f"{SITE_BASE}/summary", {"event": REFERENCE_EVENT})
    found = []
    for team in summary.get("boxscore", {}).get("players", []):
        for group in team.get("statistics", []):
            labels = group.get("labels", [])
            if not all(field in labels for field in REQUIRED):
                continue
            for athlete in group.get("athletes", []):
                if str(athlete.get("athlete", {}).get("id")) != REFERENCE_PLAYER:
                    continue
                if athlete.get("didNotPlay"):
                    raise ValueError("La referencia ESPN indica DNP.")
                found.append(dd_from_stats(labels, athlete.get("stats")))
    if found != [1]:
        raise ValueError(f"Box Score ESPN no confirma el DD de referencia: {found}")
    print(f"CRUCE CDN + ESPN BOX SCORE + GAME LOG: OK ({REFERENCE_EVENT})")


def run_pilot(output_dir=None):
    errors = []
    for name, athlete_id, season_end in CASES:
        print(f"\n=== {name} | ESPN ID {athlete_id} | {season_end - 1}-{season_end} ===", flush=True)
        try:
            data = fetch_json(f"{WEB_BASE}/athletes/{athlete_id}/gamelog", {"season": season_end})
            print("Tipos devueltos:", [
                block.get("displayName") or block.get("name")
                for block in data.get("seasonTypes", [])
            ])
            records, skipped = parse_history(data, season_end)
            if athlete_id == "1966" and season_end == 2018:
                records = repair_lebron_2018(records, output_dir)
            print("Primer partido recuperado:", records[0]["game_date"])
            print("Ultimo partido recuperado:", records[-1]["game_date"])
            for competition in ("REGULAR", "PLAYOFFS"):
                subset = [row for row in records if row["season_type"] == competition]
                dd = sum(row["dd"] for row in subset)
                print(f"{competition}: partidos={len(subset)} DD={dd} sin_DD={len(subset) - dd}")
            print("Localia:", dict(Counter(row["location"] for row in records)))
            print("Rivales unicos:", len({row["opponent_id"] for row in records}))
            print("Excluidos:", dict(skipped))
            expected = EXPECTED_GAMES.get((athlete_id, season_end))
            if expected:
                reconcile_game_counts(records, expected)
            else:
                print("CONCILIACION: pendiente (temporada en curso)")
            if athlete_id == REFERENCE_PLAYER and season_end == 2027:
                check_reference_boxscore(records)
            print("MUESTRA: OK (cobertura no certificada)")
        except Exception as error:
            errors.append((name, season_end, str(error)))
            print(f"MUESTRA: ERROR: {error}", flush=True)
        time.sleep(0.5)

    print(f"\nRESULTADO: {len(CASES) - len(errors)}/{len(CASES)} muestras aprobadas")
    for error in errors:
        print("ERROR:", error)
    print("La cobertura completa y los totales oficiales requieren reconciliacion independiente.")
    return 1 if errors else 0


class ParserTests(unittest.TestCase):
    def fixture(self):
        return {
            "labels": ["PTS", "REB", "AST"],
            "events": {
                "a": {"gameDate": "2026-12-30T00:00:00Z", "atVs": "at", "opponent": {"id": "1"}},
                "b": {"gameDate": "2026-12-28T00:00:00Z", "atVs": "vs", "opponent": {"id": "2"}},
            },
            "seasonTypes": [{
                "displayName": "2026-27 Regular Season",
                "categories": [{"events": [
                    {"eventId": "a", "stats": ["15", "11", "12"]},
                    {"eventId": "b", "stats": ["9", "8", "7"]},
                ]}],
            }],
        }

    def test_dd_and_no_dd_timezone(self):
        rows, _ = parse_history(self.fixture(), 2027)
        self.assertEqual([row["dd"] for row in rows], [0, 1])
        self.assertEqual(rows[-1]["game_date"], "2026-12-29")
        self.assertEqual(rows[-1]["location"], "AWAY")

    def test_wrong_season(self):
        with self.assertRaises(ValueError):
            parse_history(self.fixture(), 2025)

    def test_missing_stats(self):
        data = self.fixture()
        data["seasonTypes"][0]["categories"][0]["events"][0]["stats"] = ["15", "", "12"]
        with self.assertRaises(ValueError):
            parse_history(data, 2027)

    def test_playoffs_and_play_in(self):
        data = self.fixture()
        event = {"eventId": "c", "stats": ["10", "10", "0"]}
        data["events"]["c"] = {"gameDate": "2026-12-29", "atVs": "vs", "opponent": {"id": "3"}}
        data["seasonTypes"].append({
            "displayName": "2026-27 Postseason",
            "categories": [{"events": [event]}],
        })
        data["seasonTypes"].append({
            "displayName": "2026-27 Play In Regular Season",
            "categories": [{"events": [{"eventId": "not-in-metadata"}]}],
        })
        rows, skipped = parse_history(data, 2027)
        self.assertEqual(Counter(row["season_type"] for row in rows), {"REGULAR": 2, "PLAYOFFS": 1})
        self.assertEqual(skipped["tipo excluido: 2026-27 Play In Regular Season"], 1)

    def test_reconciliation_rejects_missing_game(self):
        rows, _ = parse_history(self.fixture(), 2027)
        reconcile_game_counts(rows, {"REGULAR": (2, "fixture")})
        with self.assertRaises(ValueError):
            reconcile_game_counts(rows, {"REGULAR": (3, "fixture")})

    def test_duplicates(self):
        data = self.fixture()
        rows = data["seasonTypes"][0]["categories"][0]["events"]
        rows.append(rows[0])
        with self.assertRaises(ValueError):
            parse_history(data, 2027)

    def test_cutoff_and_dnp(self):
        data = self.fixture()
        data["seasonTypes"][0]["categories"][0]["events"][1]["didNotPlay"] = True
        rows, skipped = parse_history(data, 2027)
        self.assertEqual(len(rows), 1)
        self.assertEqual(skipped["DNP explicito"], 1)
        rows, skipped = parse_history(self.fixture(), 2027, date(2026, 12, 28))
        self.assertEqual(len(rows), 1)
        self.assertEqual(skipped["posterior al corte"], 1)



class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.season = {"year": 2018, "type": 2}
        self.team = {"id": "5", "abbreviation": "CLE"}
        self.opponent = {"id": "2", "abbreviation": "BOS"}
        self.events = [
            {"id": event_id, "date": day, "season": self.season, "competitions": [{
                "id": event_id, "date": day,
                "status": {"type": {"completed": True, "name": "STATUS_FINAL"}},
                "competitors": [
                    {"team": self.team, "homeAway": "home"},
                    {"team": self.opponent, "homeAway": "away"},
                ],
            }]}
            for event_id, day in (("a", "2017-10-18T00:00:00Z"), ("b", "2017-10-20T00:00:00Z"),
                                  ("c", "2017-10-22T00:00:00Z"))
        ]

    def schedule(self):
        return parse_regular_schedule(
            {"team": self.team, "season": self.season, "events": self.events},
            "5", 2018, CUTOFF, 3,
        )

    def summary(self, event_id, dd=1):
        event = next(event for event in self.events if event["id"] == event_id)
        return {
            "header": {"id": event_id, "season": self.season, "competitions": event["competitions"]},
            "boxscore": {"players": [
                {"team": self.team, "statistics": [{"labels": ["PTS", "REB", "AST"],
                    "athletes": [{"athlete": {"id": "1966"}, "stats": ["20", "11" if dd else "9", "5"]}]}]},
                {"team": self.opponent, "statistics": []},
            ]},
        }


    def test_rebuild_uses_every_boxscore_even_when_gamelog_disagrees(self):
        schedule = self.schedule()
        fetched = []
        def fetch(event_id):
            fetched.append(event_id)
            return self.summary(event_id, int(event_id != "b"))
        rebuilt, errors = rebuild_regular_from_boxscores(schedule, "1966", 2018, fetch)
        self.assertEqual(fetched, ["a", "b", "c"])
        self.assertEqual(errors, [])
        self.assertEqual([row["dd"] for row in rebuilt], [1, 0, 1])
        original = [{**schedule["a"], "dd": 1},
                    {**schedule["b"], "event_id": "old-b", "dd": 1}]
        audit = audit_rebuilt_history(original, rebuilt)
        self.assertEqual(audit["exact_id_and_context"], 1)
        self.assertEqual(audit["context_only"], 1)
        self.assertEqual([row["event_id"] for row in audit["boxscore_only"]], ["c"])
        self.assertEqual([issue["kind"] for issue in audit["issues"]],
                         ["DIFFERENT_EVENT_ID", "DD_CONFLICT"])
        self.assertEqual(rebuilt[1]["event_id"], "b")
        self.assertEqual(rebuilt[1]["dd"], 0)

    def test_rebuild_reports_incomplete_not_zero(self):
        def fetch(event_id):
            summary = self.summary(event_id)
            if event_id == "b":
                summary["boxscore"]["players"][0]["statistics"][0]["athletes"] = []
            return summary
        rows, errors = rebuild_regular_from_boxscores(self.schedule(), "1966", 2018, fetch)
        self.assertEqual([row["event_id"] for row in rows], ["a", "c"])
        self.assertEqual([error["event_id"] for error in errors], ["b"])

    def test_audit_does_not_match_wrong_context_same_id(self):
        rebuilt, _ = rebuild_regular_from_boxscores(self.schedule(), "1966", 2018, self.summary)
        original = [{**rebuilt[0], "location": "AWAY"}]
        audit = audit_rebuilt_history(original, rebuilt)
        self.assertEqual(audit["exact_id_and_context"], 0)
        self.assertEqual(len(audit["boxscore_only"]), 3)
        self.assertEqual(audit["issues"][0]["kind"], "ID_CONTEXT_CONFLICT")

    def test_rebuild_rejects_duplicate_date(self):
        schedule = self.schedule()
        schedule["b"]["game_date"] = schedule["a"]["game_date"]
        with self.assertRaisesRegex(ValueError, "misma fecha"):
            rebuild_regular_from_boxscores(schedule, "1966", 2018, self.summary)

    def test_recovers_dd_and_no_dd_with_provenance(self):
        schedule = self.schedule()
        rows, recovered = reconcile_full_team_season(
            [{**schedule["a"], "dd": 0}], schedule, "1966", 2018,
            lambda event_id: self.summary(event_id, int(event_id == "b")),
        )
        self.assertEqual([row["dd"] for row in rows], [0, 1, 0])
        self.assertEqual([row["event_id"] for row in recovered], ["b", "c"])
        self.assertEqual([row["source"] for row in rows], ["ESPN_GAMELOG", "ESPN_BOXSCORE", "ESPN_BOXSCORE"])
        self.assertEqual(rows[1]["espn_player_id"], "1966")
        self.assertEqual(rows[1]["team_id"], "5")
        self.assertEqual(rows[1]["game_date"], "2017-10-19")

    def test_scoreboard_calendar(self):
        schedule = collect_regular_scoreboard(
            "5", 2018, date(2017, 10, 17), date(2017, 10, 22), 3,
            lambda start, end: {"events": self.events},
        )
        self.assertEqual(set(schedule), {"a", "b", "c"})

    def test_scoreboard_utc_date_accepted(self):
        schedule = collect_regular_scoreboard(
            "5", 2018, date(2017, 10, 17), date(2017, 10, 18), 1,
            lambda start, end: {"events": [self.events[0]]} if start.day == 18 else {"events": []},
            window_days=1,
        )
        self.assertEqual(schedule["a"]["game_date"], "2017-10-17")

    def test_scoreboard_wrong_range(self):
        with self.assertRaisesRegex(ValueError, "fecha ajena"):
            collect_regular_scoreboard("5", 2018, date(2017, 10, 1), date(2017, 10, 7), 3,
                                       lambda start, end: {"events": self.events})

    def test_scoreboard_missing_games(self):
        with self.assertRaisesRegex(ValueError, "incompleto"):
            collect_regular_scoreboard("5", 2018, date(2017, 10, 17), date(2017, 10, 22), 3,
                                       lambda start, end: {"events": self.events[:2]})

    def test_schedule_type_separate(self):
        payload = {"team": self.team, "season": {"year": 2018}, "seasonType": {"id": "2"},
                   "events": self.events}
        self.assertEqual(len(parse_regular_schedule(payload, "5", 2018, CUTOFF, 3)), 3)

    def test_schedule_type_event_only(self):
        payload = {"team": self.team, "season": {"year": 2018}, "events": self.events}
        self.assertEqual(len(parse_regular_schedule(payload, "5", 2018, CUTOFF, 3)), 3)

    def test_unverified_type_rejected(self):
        for event in self.events:
            event["season"] = {"year": 2018}
        payload = {"team": self.team, "season": {"year": 2018}, "events": self.events}
        with self.assertRaisesRegex(ValueError, "No se acredita"):
            parse_regular_schedule(payload, "5", 2018, CUTOFF, 3)

    def test_incomplete_schedule(self):
        self.events.pop()
        with self.assertRaisesRegex(ValueError, "Calendario incompleto"):
            self.schedule()

    def test_nonfinal_schedule(self):
        self.events[0]["competitions"][0]["status"]["type"]["completed"] = False
        with self.assertRaisesRegex(ValueError, "no finalizado"):
            self.schedule()

    def test_conflicting_log(self):
        schedule = self.schedule()
        with self.assertRaisesRegex(ValueError, "Conflicto"):
            reconcile_full_team_season(
                [{**schedule["a"], "location": "AWAY", "dd": 1}], schedule,
                "1966", 2018, self.summary,
            )

    def test_rejects_missing_player(self):
        summary = self.summary("b")
        summary["boxscore"]["players"][0]["statistics"][0]["athletes"] = []
        with self.assertRaisesRegex(ValueError, "ausente o duplicado"):
            recover_boxscore(summary, self.schedule()["b"], "1966", 2018)

    def test_rejects_dnp(self):
        summary = self.summary("b")
        summary["boxscore"]["players"][0]["statistics"][0]["athletes"][0]["didNotPlay"] = True
        with self.assertRaisesRegex(ValueError, "DNP"):
            recover_boxscore(summary, self.schedule()["b"], "1966", 2018)

    def test_rejects_wrong_event(self):
        with self.assertRaisesRegex(ValueError, "otro evento"):
            recover_boxscore(self.summary("a"), self.schedule()["b"], "1966", 2018)

    def test_rejects_wrong_season(self):
        summary = self.summary("b")
        summary["header"]["season"] = {"year": 2018, "type": 3}
        with self.assertRaisesRegex(ValueError, "otra temporada"):
            recover_boxscore(summary, self.schedule()["b"], "1966", 2018)

    def test_rejects_incomplete_stats(self):
        summary = self.summary("b")
        summary["boxscore"]["players"][0]["statistics"][0]["athletes"][0]["stats"] = ["20", "", "5"]
        with self.assertRaisesRegex(ValueError, "Valor invalido"):
            recover_boxscore(summary, self.schedule()["b"], "1966", 2018)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output-dir", type=Path, help="Directorio temporal de auditoría")
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["test_espn_player_history.py"], verbosity=2)
    else:
        raise SystemExit(run_pilot(args.output_dir))

