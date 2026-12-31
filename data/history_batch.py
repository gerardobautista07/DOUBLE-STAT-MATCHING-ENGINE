"""Carga incremental ESPN por jornada: una descarga por evento, todos los activos.

Los datos de jornada son observaciones PARTIAL, no certificados de temporada.
La ausencia de un atleta en un Box Score no se interpreta como DNP.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from data.history_store import connect_history, save_inventory, store_season, iso_date
from data.season_calendar import in_season

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
ET = ZoneInfo("America/New_York")
COMPETITIONS = {"2": "REGULAR", "3": "PLAYOFFS"}


def timestamp_day(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Timestamp sin zona.")
    return stamp.astimezone(ET).date().isoformat()


def season_context(payload):
    season = payload.get("season") or {}
    kind = season.get("type")
    if isinstance(kind, dict):
        kind = kind.get("id") or kind.get("type")
    separate = payload.get("seasonType") or {}
    other = separate.get("id") or separate.get("type") if isinstance(separate, dict) else separate
    if kind and other and str(kind) != str(other):
        raise ValueError("Tipos de temporada incompatibles.")
    return int(season["year"]), str(kind or other or "")


def event_context(event):
    event_id = str(event.get("id") or "")
    if not event_id:
        raise ValueError("Evento sin ID.")
    year, kind = season_context(event)
    competitions = event.get("competitions", [])
    if len(competitions) != 1:
        raise ValueError("Competición no única.")
    competition = competitions[0]
    if str(competition.get("id") or event_id) != event_id:
        raise ValueError("ID de competición no coincide.")
    # Play-in y otros partidos especiales identificados explícitamente.
    notes = json.dumps([event.get("notes"), competition.get("notes"),
                        event.get("name"), event.get("season")]).casefold()
    if any(marker in notes for marker in ("play-in", "play in", "all-star", "all star",
                                          "nba cup championship", "nba cup final")):
        return None
    if kind not in COMPETITIONS:
        if kind not in ("1", "4", "5"):
            raise ValueError("Tipo de competición desconocido.")
        return None
    status = (competition.get("status") or event.get("status") or {}).get("type", {})
    if status.get("completed") is not True or status.get("name") not in (None, "STATUS_FINAL", "STATUS_FINAL_OVERTIME"):
        raise ValueError("Partido no finalizado.")
    timestamp = competition.get("date") or event.get("date")
    day = timestamp_day(timestamp)
    if not in_season(day, year, COMPETITIONS[kind]):
        raise ValueError("Fecha fuera de temporada.")
    sides = {}
    for item in competition.get("competitors", []):
        side = item.get("homeAway", "").upper()
        team = str((item.get("team") or {}).get("id") or item.get("id") or "")
        if side not in ("HOME", "AWAY") or side in sides or not team:
            raise ValueError("Equipo/localía ambiguo.")
        sides[side] = team
    if set(sides) != {"HOME", "AWAY"} or len(set(sides.values())) != 2:
        raise ValueError("Equipos incompletos.")
    return {"event_id": event_id, "season_end": year, "season_type": COMPETITIONS[kind],
            "game_date": day, "game_timestamp": timestamp, "sides": sides}


def parse_boxscore(payload, expected, active_ids):
    header = payload.get("header") or {}
    actual = event_context(header)
    keys = ("event_id", "season_end", "season_type", "game_date", "sides")
    if actual is None or any(actual[k] != expected[k] for k in keys):
        raise ValueError("Box Score no coincide con marcador.")
    teams = payload.get("boxscore", {}).get("players", [])
    ids = [str((team.get("team") or {}).get("id") or "") for team in teams]
    if len(ids) != 2 or set(ids) != set(expected["sides"].values()):
        raise ValueError("Box Score sin equipos completos.")
    records, seen, dnp = [], set(), set()
    for team, tid in zip(teams, ids):
        groups = [g for g in team.get("statistics", []) if all(k in g.get("labels", []) for k in ("PTS", "REB", "AST"))]
        if len(groups) != 1:
            raise ValueError("Grupo estadístico ausente o ambiguo.")
        group = groups[0]
        labels = group["labels"]
        if any(labels.count(k) != 1 for k in ("PTS", "REB", "AST")):
            raise ValueError("Columnas DD duplicadas.")
        athletes = group.get("athletes")
        if not isinstance(athletes, list) or not athletes:
            raise ValueError("Sin jugadores.")
        location = next(side for side, value in expected["sides"].items() if value == tid)
        for row in athletes:
            aid = str((row.get("athlete") or {}).get("id") or "")
            if not aid or aid in seen:
                raise ValueError("Jugador sin ID o duplicado.")
            seen.add(aid)
            if row.get("didNotPlay") is True or row.get("played") is False:
                if aid in active_ids:
                    dnp.add(aid)
                continue
            if aid not in active_ids:
                continue
            values = row.get("stats")
            if not isinstance(values, list) or len(values) != len(labels):
                raise ValueError(f"Fila incompleta para activo {aid}.")
            if "MIN" in labels and values[labels.index("MIN")] in (None, "", "--"):
                continue
            counts = [str(values[labels.index(k)]).strip() for k in ("PTS","REB","AST","STL","BLK") if k in labels]
            if any(not n.isascii() or not n.isdecimal() for n in counts):
                raise ValueError(f"Datos DD inválidos para activo {aid}.")
            records.append({k: expected[k] for k in keys if k != "sides"} |
                           {"game_timestamp": expected["game_timestamp"], "espn_player_id": aid,
                            "team_id": tid, "opponent_id": next(i for i in ids if i != tid),
                            "location": location, "dd": int(sum(int(n) >= 10 for n in counts) >= 2),
                            "source": "ESPN_BOXSCORE"})
    return records, dnp


class CachedESPN:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def __call__(self, endpoint, params):
        url = f"{BASE}/{endpoint}?{urlencode(params)}"
        path = self.directory / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.exists():
            payload = json.loads(path.read_text())
        else:
            time.sleep(0.6)
            req = Request(url, headers={"Accept": "application/json", "User-Agent": "DD-Engine-Pilot/1.0"})
            with urlopen(req, timeout=30) as response:
                payload = json.load(response)
            if not isinstance(payload, dict):
                raise ValueError("ESPN no devolvió objeto.")
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload))
            tmp.replace(path)
        return payload


def collect_day(day, fetch, active_ids, sports_rows=None):
    """Dos fechas fuente para cubrir agrupaciones UTC; IDs deduplicados."""
    day = iso_date(day)
    requested = date.fromisoformat(day)
    schedule = {}
    for query_day in (requested, requested + timedelta(days=1)):
        payload = fetch("scoreboard", {"dates": query_day.strftime("%Y%m%d"), "limit": 100})
        events = payload.get("events")
        if not isinstance(events, list) or len(events) >= 100:
            raise ValueError("Marcador ausente o saturado.")
        for event in events:
            if timestamp_day(event["date"]) != day:
                continue
            context = event_context(event)
            if context is None:
                continue
            key = context["event_id"]
            if key in schedule and schedule[key] != context:
                raise ValueError("Evento duplicado con distinto contexto.")
            schedule[key] = context
    records, dnp, failures = [], set(), []
    sports_errors = []
    for key, context in sorted(schedule.items()):
        try:
            payload = fetch("summary", {"event": key})
            rows, absent = parse_boxscore(payload, context, active_ids)
            if sports_rows is not None:
                try:
                    from sports_probability.boxscore_stats import extract_stats
                    sports_rows.extend(extract_stats(payload, context, active_ids))
                except Exception as error:
                    sports_errors.append({"event_id": key, "error": str(error)})
            records.extend(rows)
            dnp.update(absent)
        except Exception as error:
            failures.append({"event_id": key, "error": str(error)})
    return records, {"date": day, "scheduled": len(schedule),
                     "successful": len(schedule)-len(failures), "errors": failures,
                     "sports_errors": sports_errors,
                     "played_ids": sorted({row["espn_player_id"] for row in records}),
                     "explicit_dnp_ids": sorted(dnp), "rows": len(records),
                     "dd": sum(row["dd"] for row in records)}


def persist_observations(db, rows, cutoff):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["espn_player_id"], row["season_end"], row["season_type"])].append(row)
    for (aid, year, kind), new in grouped.items():
        old = [dict(r) for r in db.execute(
            "SELECT * FROM player_games WHERE espn_player_id=? AND season_end=? AND season_type=? AND game_date<=?",
            (aid, year, kind, cutoff))]
        known = {r["event_id"]: r for r in old}
        for row in new:
            if row["event_id"] in known and row != known[row["event_id"]]:
                raise ValueError("Conflicto en observación ya almacenada.")
            known[row["event_id"]] = row
        # Si ya se conciliaron todos los partidos al corte, no degradar el registro.
        existing = db.execute("""SELECT status,expected_games,reference FROM season_coverage
            WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?""",
            (aid, year, kind, cutoff)).fetchone()
        expected, reference = (existing["expected_games"], existing["reference"]) if existing and existing["status"] == "COUNT_RECONCILED" else (None, None)
        if expected is not None and len(known) != expected:
            raise ValueError("Nuevas observaciones contradicen cobertura conciliada.")
        store_season(db, aid, year, kind, cutoff, list(known.values()), expected, reference)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--expected-games", type=int)
    args = parser.parse_args()
    if not date(2003, 7, 1) <= args.start <= args.end < datetime.now(ET).date() or (args.end-args.start).days > 6:
        parser.error("Ventana cerrada de 1 a 7 días desde 2003-04.")
    if args.expected_games is not None and args.start != args.end:
        parser.error("El conteo externo solo se admite para una fecha.")
    from data.nba_players import build_active_identity_inventory
    db = connect_history(args.db)
    db.execute("""CREATE TABLE IF NOT EXISTS history_day_audit (
        game_date TEXT PRIMARY KEY, audit_json TEXT NOT NULL)""")
    try:
        # Congela inventario al iniciar. Al reanudar conserva la misma instantánea.
        snapshot = db.execute("SELECT MAX(snapshot_date) FROM active_inventory").fetchone()[0]
        if snapshot is None:
            snapshot = datetime.now(ET).date().isoformat()
            save_inventory(db, snapshot, build_active_identity_inventory())
        inventory = [dict(r) for r in db.execute("SELECT * FROM active_inventory WHERE snapshot_date=?", (snapshot,))]
        active = {r["espn_player_id"] for r in inventory if r["espn_player_id"]}
        reports = []
        fetch = CachedESPN(args.cache)
        current = args.start
        while current <= args.end:
            try:
                sports_rows = []
                rows, report = collect_day(current.isoformat(), fetch, active, sports_rows)
                if args.expected_games is not None and report["scheduled"] != args.expected_games:
                    raise ValueError(f"Marcador no coincide con conteo externo: {report['scheduled']} != {args.expected_games}")
                persist_observations(db, rows, current.isoformat())
                try:
                    from sports_probability.boxscore_stats import persist_stats
                    persist_stats(db, sports_rows, observations=rows)
                    report["sports_rows"] = len(sports_rows)
                except Exception as error:
                    report["sports_errors"].append({"error": str(error)})
                    report["sports_rows"] = 0
            except Exception as error:
                report = {"date": current.isoformat(), "errors": [{"error": str(error)}]}
            reports.append(report)
            with db:
                db.execute("""INSERT INTO history_day_audit VALUES (?,?)
                    ON CONFLICT(game_date) DO UPDATE SET audit_json=excluded.audit_json""",
                    (current.isoformat(), json.dumps(report)))
            print("JORNADA:", json.dumps({k:v for k,v in report.items() if not k.endswith("_ids")}), flush=True)
            current += timedelta(days=1)
        played = {aid for r in reports for aid in r.get("played_ids", [])}
        dnp = {aid for r in reports for aid in r.get("explicit_dnp_ids", [])}
        historical = {r["espn_player_id"]: r["games"] for r in db.execute(
            "SELECT espn_player_id, COUNT(*) AS games FROM player_games GROUP BY espn_player_id")}
        coverage = []
        for r in inventory:
            aid = r["espn_player_id"]
            status = ("NO_ESPN_ID" if not aid else "OBSERVED_PLAYED" if aid in played else
                      "EXPLICIT_DNP" if aid in dnp else "NOT_OBSERVED")
            coverage.append({"candidate_key": r["candidate_key"], "name": r["full_name"], "status": status,
                             "observed_history_games": historical.get(aid, 0),
                             "career_complete": False})
        result = {"snapshot": snapshot, "inventory": len(inventory), "coverage": coverage,
                  "status_counts": dict(Counter(r["status"] for r in coverage)), "days": reports,
                  "candidates_with_observed_history": len(historical),
                  "database_games": db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],
                  "audited_dates": db.execute("SELECT COUNT(*) FROM history_day_audit").fetchone()[0],
                  "integrity": db.execute("PRAGMA integrity_check").fetchone()[0],
                  "scope": "PARTIAL_ONLY"}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False))
        print("BASE:", json.dumps({k:v for k,v in result.items() if k not in ("coverage", "days")}), flush=True)
        return int(result["integrity"] != "ok" or any(r["errors"] for r in reports))
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
