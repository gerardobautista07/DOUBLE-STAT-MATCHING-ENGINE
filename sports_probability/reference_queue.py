"""Identify seasons needing independent GP evidence; never invent references."""
import argparse
import json
from pathlib import Path
from data.history_store import connect_history


def reference_queue(db):
    rows = db.execute("""SELECT espn_player_id,season_end,season_type,
        COUNT(*) AS observed_games, MIN(game_date) AS first_game,
        MAX(game_date) AS last_game
        FROM effective_player_games
        GROUP BY espn_player_id,season_end,season_type
        HAVING COUNT(*)>20
        ORDER BY COUNT(*) DESC,espn_player_id,season_end,season_type""").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        aid,year,kind = (item[k] for k in ("espn_player_id","season_end","season_type"))
        anchor = db.execute("""SELECT cutoff FROM season_coverage
            WHERE espn_player_id=? AND season_end=? AND season_type=?
            AND status='COUNT_RECONCILED' AND observed_games=expected_games
            AND cutoff>=? AND expected_games=? AND reference IS NOT NULL
            AND TRIM(reference)<>'' LIMIT 1""",
            (aid,year,kind,item["last_game"],item["observed_games"])).fetchone()
        if anchor:
            continue
        item["potential_upper_bound"] = item["observed_games"]-20
        item["required_evidence"] = "Independent GP count, verified identity, competition and cutoff"
        item["status"] = "REFERENCE_REQUIRED"
        result.append(item)
    return {"seasons":len(result),"potential_upper_bound":sum(r["potential_upper_bound"] for r in result),
            "queue":result,"note":"Upper bound only; not verified training examples."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if not a.db.is_file():
        p.error("Existing database required")
    db=connect_history(a.db)
    try:
        report=reference_queue(db)
    finally:
        db.close()
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!="queue"},indent=2))


if __name__=="__main__":
    main()
