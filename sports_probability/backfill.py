"""Enrich existing DD observations without changing historical records."""
import argparse
import json
from datetime import date
from sports_probability.retrospective import verify_prefix
from pathlib import Path

from data.history_batch import CachedESPN, event_context, parse_boxscore
from data.history_store import connect_history, iso_date
from sports_probability.boxscore_stats import SCHEMA, extract_stats, persist_stats


def backfill(db, fetch, *, cutoff, limit=20):
    cutoff = iso_date(cutoff)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    db.execute(SCHEMA)
    db.execute("""CREATE TABLE IF NOT EXISTS sports_backfill_audit (
        event_id TEXT PRIMARY KEY, attempts INTEGER NOT NULL,
        report_json TEXT NOT NULL)""")
    db.execute("CREATE TEMP TABLE IF NOT EXISTS sports_priority (event_id TEXT PRIMARY KEY, weight INTEGER NOT NULL)")
    db.execute("DELETE FROM sports_priority")
    targets = db.execute("""SELECT espn_player_id,season_end,season_type,game_date
        FROM effective_player_games WHERE game_date<=?""",(cutoff,)).fetchall()
    for aid,year,kind,day in targets:
        evidence = verify_prefix(db,aid=aid,year=year,kind=kind,target_date=date.fromisoformat(day))
        if evidence["status"]!="RETROSPECTIVE_PREFIX_MATCHED" or evidence["games"]<20:
            continue
        db.execute("""INSERT INTO sports_priority
            SELECT event_id,1 FROM (
                SELECT event_id FROM player_games WHERE espn_player_id=? AND season_end=?
                AND season_type=? AND game_date<? ORDER BY game_date DESC,event_id DESC LIMIT 20
            ) WHERE 1
            ON CONFLICT(event_id) DO UPDATE SET weight=weight+1""",(aid,year,kind,day))
    queue = db.execute("""SELECT g.event_id FROM player_games g
        LEFT JOIN sports_game_stats s USING (espn_player_id,event_id)
        LEFT JOIN sports_backfill_audit a ON a.event_id=g.event_id
        LEFT JOIN sports_priority p ON p.event_id=g.event_id
        WHERE s.event_id IS NULL AND g.game_date<=?
        GROUP BY g.event_id
        ORDER BY COALESCE(MAX(a.attempts),0), COALESCE(MAX(p.weight),0) DESC, MIN(g.game_date), g.event_id
        LIMIT ?""", (cutoff,limit)).fetchall()
    reports = []
    for (event,) in queue:
        report = {"event_id":event,"stored":0,"errors":[]}
        try:
            known = {r["espn_player_id"]:dict(r) for r in db.execute(
                """SELECT g.* FROM player_games g LEFT JOIN sports_game_stats s
                   USING (espn_player_id,event_id)
                   WHERE g.event_id=? AND g.game_date<=? AND s.event_id IS NULL""",
                (event,cutoff))}
            payload = fetch("summary", {"event":event})
            context = event_context(payload.get("header") or {})
            if context is None or context["event_id"] != event or context["game_date"] > cutoff:
                raise ValueError("Invalid event context")
            rows,_ = parse_boxscore(payload,context,set(known))
            fields = ("game_date","season_end","season_type","team_id","opponent_id","location","dd")
            eligible = {r["espn_player_id"] for r in rows
                        if all(r[k]==known[r["espn_player_id"]][k] for k in fields)}
            for aid in sorted(set(known)-eligible):
                report["errors"].append({"player":aid,"error":"Missing or conflicting observation"})
            for aid in sorted(eligible):
                try:
                    stats = extract_stats(payload,context,{aid})
                    if len(stats)!=1:
                        raise ValueError("Missing sports row")
                    persist_stats(db,stats,observations=rows)
                    report["stored"] += 1
                except Exception as error:
                    report["errors"].append({"player":aid,"error":str(error)})
        except Exception as error:
            report["errors"].append({"error":str(error)})
        with db:
            db.execute("""INSERT INTO sports_backfill_audit VALUES (?,1,?)
                ON CONFLICT(event_id) DO UPDATE SET attempts=attempts+1,
                report_json=excluded.report_json""",(event,json.dumps(report)))
        reports.append(report)
    remaining = db.execute("""SELECT COUNT(*) FROM player_games g
        LEFT JOIN sports_game_stats s USING (espn_player_id,event_id)
        WHERE s.event_id IS NULL AND g.game_date<=?""",(cutoff,)).fetchone()[0]
    return {"cutoff":cutoff,"events":reports,"stored":sum(r["stored"] for r in reports),
            "remaining_rows":remaining}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--cutoff",required=True)
    parser.add_argument("--limit",type=int,default=20)
    parser.add_argument("--report",type=Path,required=True)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Existing historical database required")
    db = connect_history(args.db)
    try:
        report = backfill(db,CachedESPN(args.cache),cutoff=args.cutoff,limit=args.limit)
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2),encoding="utf-8")
    finally:
        db.close()


if __name__ == "__main__":
    main()
