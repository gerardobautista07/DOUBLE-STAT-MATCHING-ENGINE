"""ESPN game-log staging and targeted Box Score backfill (active inventory only).

A game log is a candidate event index, never a certified career total.
Only matching final Box Scores enter player_games; disagreements are retained.
"""
import argparse
from collections import Counter
from datetime import date, datetime
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from data.history_batch import CachedESPN, ET, event_context, parse_boxscore, persist_observations
from data.history_store import connect_history, iso_date
from data.season_calendar import in_season

WEB_BASE = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba"
FIELDS = ("game_date", "season_type", "opponent_id", "location", "dd")
SCHEMA = """
CREATE TABLE IF NOT EXISTS gamelog_index (
    espn_player_id TEXT NOT NULL,
    season_end INTEGER NOT NULL,
    cutoff TEXT NOT NULL,
    event_id TEXT NOT NULL,
    game_date TEXT NOT NULL,
    season_type TEXT NOT NULL CHECK (season_type IN ('REGULAR','PLAYOFFS')),
    opponent_id TEXT NOT NULL,
    location TEXT NOT NULL CHECK (location IN ('HOME','AWAY')),
    dd INTEGER NOT NULL CHECK (dd IN (0,1)),
    PRIMARY KEY (espn_player_id,season_end,cutoff,event_id)
);
CREATE TABLE IF NOT EXISTS gamelog_hydration_audit (
    espn_player_id TEXT NOT NULL,
    season_end INTEGER NOT NULL,
    cutoff TEXT NOT NULL,
    event_id TEXT NOT NULL,
    status TEXT NOT NULL,
    error TEXT,
    PRIMARY KEY (espn_player_id,season_end,cutoff,event_id)
);
CREATE TABLE IF NOT EXISTS event_backfill_audit (
    event_id TEXT NOT NULL,
    season_end INTEGER NOT NULL,
    cutoff TEXT NOT NULL,
    status TEXT NOT NULL,
    audit_json TEXT NOT NULL,
    PRIMARY KEY (event_id,season_end,cutoff)
);
CREATE TABLE IF NOT EXISTS gamelog_index_audit (
    espn_player_id TEXT NOT NULL,
    season_end INTEGER NOT NULL,
    cutoff TEXT NOT NULL,
    status TEXT NOT NULL,
    audit_json TEXT NOT NULL,
    PRIMARY KEY (espn_player_id,season_end,cutoff)
);
"""


def init_index(db):
    db.executescript(SCHEMA)


def fetch_gamelog(aid, year):
    time.sleep(0.6)
    url = f"{WEB_BASE}/athletes/{aid}/gamelog?{urlencode({'season':year})}"
    req = Request(url, headers={"Accept":"application/json","User-Agent":"DD-Engine-Pilot/1.0"})
    with urlopen(req, timeout=30) as response:
        payload = json.load(response)
    if not isinstance(payload, dict):
        raise ValueError("ESPN devolvió un objeto inesperado.")
    return payload


def parse_index(payload, year, cutoff):
    """Valida esquema, temporada y contexto, sin inferir el equipo histórico."""
    cutoff = iso_date(cutoff)
    labels = payload.get("labels", [])
    metadata, blocks = payload.get("events"), payload.get("seasonTypes")
    if not isinstance(metadata, dict) or not isinstance(blocks, list):
        raise ValueError(f"Esquema de game log desconocido: claves={sorted(payload)}")
    if not blocks:
        return [], {"empty_response": True}
    if not isinstance(labels, list) or any(labels.count(k) != 1 for k in ("PTS","REB","AST")):
        raise ValueError("Columnas DD inválidas.")
    season = re.compile(rf"\b{year-1}\s*[-–]\s*(?:{year}|{year%100:02d})\b")
    result, skipped = {}, Counter()
    for block in blocks:
        label = str(block.get("displayName") or block.get("name") or "")
        low = label.casefold()
        if any(k in low for k in ("play-in","play in","preseason","all-star","all star","exhibition","nba cup final")):
            skipped["competition_excluded"] += 1
            continue
        if "regular season" in low:
            kind = "REGULAR"
        elif "playoff" in low or "postseason" in low:
            kind = "PLAYOFFS"
        else:
            skipped["unrecognized_block"] += 1
            continue
        if not season.search(label):
            raise ValueError(f"Temporada distinta a la solicitada: {label}")
        for category in block.get("categories", []):
            for entry in category.get("events", []):
                event = str(entry.get("eventId") or "")
                if not event or event not in metadata or event in result:
                    raise ValueError("Evento ausente o duplicado.")
                meta = metadata[event]
                value = meta.get("gameDate")
                if not isinstance(value,str):
                    raise ValueError("Fecha de juego ausente.")
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
                    day = iso_date(value)
                else:
                    stamp = datetime.fromisoformat(value.replace("Z","+00:00"))
                    if stamp.tzinfo is None:
                        raise ValueError("Fecha sin zona.")
                    day = stamp.astimezone(ET).date().isoformat()
                if day > cutoff:
                    skipped["after_cutoff"] += 1
                    continue
                if not in_season(day, year, kind):
                    raise ValueError("Evento fuera de temporada.")
                if any(item.get("didNotPlay") is True or item.get("played") is False for item in (entry,meta)):
                    skipped["explicit_dnp"] += 1
                    continue
                if any(item.get("gameProcessed") is False for item in (entry,meta)):
                    raise ValueError("Partido sin procesar.")
                notes = json.dumps([meta.get("eventNote"),meta.get("seasonTypeName")]).casefold()
                if any(k in notes for k in ("play-in","play in","all-star","all star","nba cup final")):
                    skipped["special_game"] += 1
                    continue
                opponent = str((meta.get("opponent") or {}).get("id") or "")
                side = str(meta.get("homeAway") or meta.get("atVs") or "").casefold()
                location = {"home":"HOME","vs":"HOME","vs.":"HOME","away":"AWAY","at":"AWAY","@":"AWAY"}.get(side)
                values = entry.get("stats")
                if not opponent or location is None or not isinstance(values,list) or len(values)!=len(labels):
                    raise ValueError("Contexto o estadística incompleta.")
                counts = [str(values[labels.index(k)]).strip() for k in ("PTS","REB","AST","STL","BLK") if k in labels]
                if any(not n.isascii() or not n.isdecimal() for n in counts):
                    raise ValueError("Estadística DD inválida.")
                result[event] = {"event_id":event,"game_date":day,"season_type":kind,
                                 "opponent_id":opponent,"location":location,
                                 "dd":int(sum(int(n)>=10 for n in counts)>=2)}
    return sorted(result.values(),key=lambda r:(r["game_date"],r["event_id"])),dict(skipped)


def compare_observed(db, aid, year, cutoff, rows):
    candidates = {r["event_id"]:r for r in rows}
    actual = {r["event_id"]:dict(r) for r in db.execute(
        """SELECT * FROM effective_player_games WHERE espn_player_id=? AND season_end=?
           AND game_date<=?""",(aid,year,cutoff))}
    matched, conflicts = [], []
    for event in sorted(candidates.keys() & actual.keys()):
        mismatch = [f for f in FIELDS if candidates[event][f] != actual[event][f]]
        if mismatch:
            conflicts.append({"event_id":event,"fields":mismatch,
                              "gamelog":{f:candidates[event][f] for f in mismatch},
                              "observed":{f:actual[event][f] for f in mismatch}})
        else:
            matched.append(event)
    return {"matched":len(matched),"conflicts":conflicts,
            "missing_from_observations":sorted(candidates.keys()-actual.keys()),
            "missing_from_index":sorted(actual.keys()-candidates.keys())}


def store_index(db, aid, year, cutoff, rows, skipped):
    aid = str(aid)
    if not db.execute("""SELECT 1 FROM active_inventory WHERE espn_player_id=?
        AND snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)""",(aid,)).fetchone():
        raise ValueError("Jugador ausente del inventario activo.")
    comparison = compare_observed(db,aid,year,cutoff,rows)
    status = ("DISCREPANCY" if comparison["conflicts"] or comparison["missing_from_index"] else
              "EMPTY_UNVERIFIED" if not rows else "INDEXED_PARTIAL")
    report = {"espn_player_id":aid,"season_end":year,"cutoff":cutoff,"status":status,
              "indexed_games":len(rows),"indexed_dd":sum(r["dd"] for r in rows),
              "by_competition":dict(Counter(r["season_type"] for r in rows)),
              "skipped":skipped,**comparison}
    with db:
        db.execute("DELETE FROM gamelog_index WHERE espn_player_id=? AND season_end=? AND cutoff=?",(aid,year,cutoff))
        db.executemany("""INSERT INTO gamelog_index VALUES (?,?,?,?,?,?,?,?,?)""",
                       [(aid,year,cutoff,r["event_id"],r["game_date"],r["season_type"],
                         r["opponent_id"],r["location"],r["dd"]) for r in rows])
        db.execute("""INSERT INTO gamelog_index_audit VALUES (?,?,?,?,?)
            ON CONFLICT(espn_player_id,season_end,cutoff) DO UPDATE SET
            status=excluded.status,audit_json=excluded.audit_json""",
                   (aid,year,cutoff,status,json.dumps(report)))
    return report


def select_pending(db, year, cutoff, limit):
    """Cola determinista; nunca descarta candidatos sin ESPN ni los cuenta como cero."""
    return [r[0] for r in db.execute("""
        SELECT i.espn_player_id FROM active_inventory i
        WHERE i.snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)
          AND i.espn_player_id IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM gamelog_index_audit a WHERE a.espn_player_id=i.espn_player_id
              AND a.season_end=? AND a.cutoff=? AND a.status!='SOURCE_ERROR')
        ORDER BY i.candidate_key LIMIT ?""",(year,cutoff,limit))]


def hydrate_index(db, aid, year, cutoff, fetch, limit):
    """Hidrata solo eventos nuevos y concordantes; no certifica la cobertura."""
    candidates = [dict(r) for r in db.execute("""SELECT * FROM gamelog_index
        WHERE espn_player_id=? AND season_end=? AND cutoff=? ORDER BY game_date,event_id""",(aid,year,cutoff))]
    comparison = compare_observed(db,aid,year,cutoff,candidates)
    pending = set(comparison["missing_from_observations"])
    inserted, errors, attempted = 0, [], 0
    sports_errors = []
    for candidate in candidates:
        event = candidate["event_id"]
        if event not in pending or attempted>=limit:
            continue
        attempted += 1
        try:
            summary = fetch("summary",{"event":event})
            context = event_context(summary.get("header") or {})
            if context is None or context["event_id"]!=event or context["season_end"]!=year:
                raise ValueError("Evento/temporada no coincide.")
            rows,_ = parse_boxscore(summary,context,{aid})
            if len(rows)!=1:
                raise ValueError("Participación no confirmada.")
            row = rows[0]
            mismatch = [f for f in FIELDS if row[f]!=candidate[f]]
            if mismatch:
                raise ValueError("Discordancia game log/Box Score: " + ",".join(mismatch))
            persist_observations(db,[row],cutoff)
            try:
                from sports_probability.boxscore_stats import extract_stats, persist_stats
                persist_stats(db, extract_stats(summary, context, {aid}), observations=rows)
            except Exception as error:
                sports_errors.append({'event_id': event, 'error': str(error)})
            inserted += 1
            status, error_text = "MATCHED", None
        except Exception as error:
            status, error_text = "UNRESOLVED", str(error)
            errors.append({"event_id":event,"error":error_text})
        with db:
            db.execute("""INSERT INTO gamelog_hydration_audit VALUES (?,?,?,?,?,?)
                ON CONFLICT(espn_player_id,season_end,cutoff,event_id) DO UPDATE SET
                status=excluded.status,error=excluded.error""",
                (aid,year,cutoff,event,status,error_text))
    after = compare_observed(db,aid,year,cutoff,candidates)
    prior = db.execute("SELECT audit_json FROM gamelog_index_audit WHERE espn_player_id=? AND season_end=? AND cutoff=?",
                       (aid,year,cutoff)).fetchone()
    if prior and candidates:
        store_index(db,aid,year,cutoff,candidates,json.loads(prior["audit_json"]).get("skipped",{}))
    return {"espn_player_id":aid,"season_end":year,"attempted":attempted,
            "inserted":inserted,"errors":errors,"sports_errors":sports_errors,**after}



def hydrate_pending_events(db, year, cutoff, fetch, limit, since=None, before_season=None):
    """One final Box Score per unique event; retain observations for all active IDs."""
    active = {r[0] for r in db.execute("""SELECT espn_player_id FROM active_inventory
        WHERE snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)
        AND espn_player_id IS NOT NULL""")}
    queue = [(r[0],r[1]) for r in db.execute("""SELECT i.event_id,i.season_end FROM gamelog_index i
        WHERE (? IS NULL OR i.season_end=?) AND (? IS NULL OR i.season_end<?) AND i.cutoff=? AND i.game_date>=?
        AND NOT EXISTS (SELECT 1 FROM player_games g WHERE g.espn_player_id=i.espn_player_id
                        AND g.event_id=i.event_id)
        AND NOT EXISTS (SELECT 1 FROM event_backfill_audit a WHERE a.event_id=i.event_id
                        AND a.season_end=i.season_end AND a.cutoff=i.cutoff AND a.status!='ERROR')
        GROUP BY i.event_id,i.season_end
        ORDER BY EXISTS(SELECT 1 FROM event_backfill_audit a WHERE a.event_id=i.event_id
                        AND a.season_end=i.season_end AND a.cutoff=i.cutoff),
        COUNT(*) DESC,MIN(i.game_date),i.event_id LIMIT ?""",
        (year,year,before_season,before_season,cutoff,iso_date(since) if since else "0001-01-01",limit))]
    results=[]
    for event,year in queue:
        report={"event_id":event,"season_end":year,"inserted":0,"conflicts":[]}
        try:
            indexed={r["espn_player_id"]:dict(r) for r in db.execute("""SELECT * FROM gamelog_index
                WHERE event_id=? AND season_end=? AND cutoff=?""",(event,year,cutoff))}
            summary=fetch("summary",{"event":event})
            context=event_context(summary.get("header") or {})
            if context is None or context["event_id"]!=event or context["season_end"]!=year or context["game_date"]>cutoff:
                raise ValueError("Evento, fecha o competición incompatible.")
            rows,dnp=parse_boxscore(summary,context,active)
            known={r["espn_player_id"]:dict(r) for r in db.execute(
                "SELECT * FROM effective_player_games WHERE event_id=?",(event,))}
            box={r["espn_player_id"]:r for r in rows}
            # El índice debe confirmar al menos la identidad, fecha y contexto de una participación.
            if not any(aid in indexed and all(row[k]==indexed[aid][k] for k in FIELDS[:-1])
                       for aid,row in box.items()):
                raise ValueError("Ninguna participación confirma el contexto del índice.")
            for aid in sorted(indexed.keys()-box.keys()):
                report["conflicts"].append({"espn_player_id":aid,"fields":["DNP" if aid in dnp else "NOT_FOUND"]})
            for aid,row in box.items():
                prior=known.get(aid)
                if prior is not None:
                    conflicts=[k for k in (*FIELDS,"team_id","season_end") if prior[k]!=row[k]]
                    if conflicts:
                        report["conflicts"].append({"espn_player_id":aid,"fields":conflicts,"source":"PERSISTED"})
                    continue
                candidate=indexed.get(aid)
                if candidate is not None:
                    conflicts=[k for k in FIELDS if candidate[k]!=row[k]]
                    if conflicts:
                        report["conflicts"].append({"espn_player_id":aid,"fields":conflicts,"source":"GAMELOG"})
                        continue
                try:
                    persist_observations(db,[row],cutoff)
                except ValueError as exc:
                    report["conflicts"].append({"espn_player_id":aid,"fields":[str(exc)],"source":"COVERAGE"})
                    continue
                report["inserted"]+=1
            report["sports_errors"] = []
            report["sports_rows"] = 0
            conflicted = {item["espn_player_id"] for item in report["conflicts"]}
            eligible = set(box) - conflicted
            try:
                from sports_probability.boxscore_stats import extract_stats, persist_stats
                sports = extract_stats(summary, context, eligible)
                persist_stats(db, sports, observations=rows)
                report["sports_rows"] = len(sports)
            except Exception as error:
                report["sports_errors"].append(str(error))
            report["status"]="REVIEW" if report["conflicts"] else "OBSERVED"
            report["active_participants"]=len(rows)
        except Exception as error:
            report["status"]="ERROR"
            report["error"]=str(error)
        with db:
            db.execute("""INSERT INTO event_backfill_audit VALUES (?,?,?,?,?)
                ON CONFLICT(event_id,season_end,cutoff) DO UPDATE SET
                status=excluded.status,audit_json=excluded.audit_json""",
                (event,year,cutoff,report["status"],json.dumps(report)))
        results.append(report)
        print("EVENT BACKFILL:",json.dumps(report),flush=True)
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--cutoff",required=True)
    parser.add_argument("--season",type=int,required=True)
    parser.add_argument("--limit",type=int,default=30)
    parser.add_argument("--sample",action="append",default=[],help="ESPN_ID:season (additional diagnostic)")
    parser.add_argument("--hydrate",action="append",default=[],help="ESPN_ID:season")
    parser.add_argument("--hydrate-limit",type=int,default=60)
    parser.add_argument("--hydrate-events",type=int,default=0)
    parser.add_argument("--event-since",help="Lower Eastern date bound for unique event backfill")
    parser.add_argument("--historical-events",type=int,default=0,help="Unique events in seasons older than --season")
    args=parser.parse_args()
    cutoff=iso_date(args.cutoff)
    if cutoff>=datetime.now(ET).date().isoformat() or not 2004<=args.season<=date.fromisoformat(cutoff).year+1:
        parser.error("Corte o temporada fuera de alcance.")
    if not 0<=args.limit<=100 or not 0<=args.hydrate_limit<=100 or not 0<=args.hydrate_events<=100 or not 0<=args.historical_events<=100:
        parser.error("Límites de lote: 0..100.")
    db=connect_history(args.db)
    try:
        init_index(db)
        inventory=[dict(r) for r in db.execute("""SELECT * FROM active_inventory WHERE
             snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory) ORDER BY candidate_key""")]
        if not inventory:
            raise ValueError("Se requiere inventario activo.")
        active={r["espn_player_id"] for r in inventory if r["espn_player_id"]}
        def pair(value):
            aid,year=value.split(":")
            if aid not in active or not 2004<=int(year)<=date.fromisoformat(cutoff).year+1:
                raise ValueError("Muestra fuera del inventario/temporada.")
            return aid,int(year)
        tasks=list(dict.fromkeys([*(pair(s) for s in args.sample),
                            *((aid,args.season) for aid in select_pending(db,args.season,cutoff,args.limit))]))
        reports=[]
        for aid,year in tasks:
            try:
                rows,skipped=parse_index(fetch_gamelog(aid,year),year,cutoff)
                report=store_index(db,aid,year,cutoff,rows,skipped)
            except Exception as error:
                report={"espn_player_id":aid,"season_end":year,"status":"SOURCE_ERROR","error":str(error)}
                # Una respuesta fallida no elimina un índice anterior.
                with db:
                    db.execute("""INSERT INTO gamelog_index_audit VALUES (?,?,?,?,?)
                       ON CONFLICT(espn_player_id,season_end,cutoff) DO NOTHING""",
                       (aid,year,cutoff,"SOURCE_ERROR",json.dumps(report)))
            reports.append(report)
            print("INDEX:",json.dumps({k:v for k,v in report.items() if k not in
                ("missing_from_observations","missing_from_index","conflicts")}),flush=True)
        hydration=[]
        fetch=CachedESPN(args.cache)
        for aid,year in (pair(s) for s in args.hydrate):
            report=hydrate_index(db,aid,year,cutoff,fetch,args.hydrate_limit)
            hydration.append(report)
            print("HYDRATE:",json.dumps({k:v for k,v in report.items() if k not in
                ("missing_from_observations","missing_from_index","conflicts")}),flush=True)
        events=hydrate_pending_events(db,args.season,cutoff,fetch,args.hydrate_events,args.event_since)
        if args.historical_events:
            events+=hydrate_pending_events(db,None,cutoff,fetch,args.historical_events,before_season=args.season)
        # Balance de todos los candidatos, incluidos los que aún no tienen ESPN.
        statuses={r["espn_player_id"]:r["status"] for r in db.execute(
            "SELECT espn_player_id,status FROM gamelog_index_audit WHERE season_end=? AND cutoff=?",
            (args.season,cutoff))}
        coverage=[{"name":r["full_name"],"candidate_key":r["candidate_key"],
                   "status":statuses.get(r["espn_player_id"],"PENDING") if r["espn_player_id"] else "NO_ESPN_ID"}
                  for r in inventory]
        result={"scope":"PARTIAL_ONLY","cutoff":cutoff,"season_end":args.season,
                "inventory":len(inventory),"status_counts":dict(Counter(r["status"] for r in coverage)),
                "coverage":coverage,"indexed_rows":db.execute("SELECT COUNT(*) FROM gamelog_index").fetchone()[0],
                "database_games":db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],
                "integrity":db.execute("PRAGMA integrity_check").fetchone()[0],
                "index_reports":reports,"hydration":hydration,"event_backfill":events}
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False))
        print("INDEX RESULT:",json.dumps({k:v for k,v in result.items() if k not in ("coverage","index_reports","hydration","event_backfill")}),flush=True)
        return int(result["integrity"]!="ok" or any(r["status"]=="SOURCE_ERROR" for r in reports)
                   or any(r["errors"] for r in hydration) or any(r["status"]=="ERROR" for r in events))
    finally:
        db.close()


if __name__=="__main__":
    raise SystemExit(main())
