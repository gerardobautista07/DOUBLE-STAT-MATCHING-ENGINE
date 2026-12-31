"""Audit retrospective candidates without promoting them into training."""
import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path
from data.history_store import connect_history
from sports_probability.retrospective import verify_prefix


def audit(db, start, end):
    counts = Counter()
    targets = db.execute("""SELECT espn_player_id,season_end,season_type,game_date
        FROM effective_player_games WHERE game_date BETWEEN ? AND ?""",
        (str(start),str(end))).fetchall()
    for aid,year,kind,day in targets:
        result = verify_prefix(db,aid=aid,year=year,kind=kind,target_date=date.fromisoformat(day))
        status = result["status"]
        if status=="RETROSPECTIVE_PREFIX_MATCHED":
            status = "MATCHED_20_PLUS" if result["games"]>=20 else "MATCHED_UNDER_20"
        counts[status]+=1
    return {"targets":len(targets),"counts":dict(counts),"point_in_time_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--start",type=date.fromisoformat,required=True)
    p.add_argument("--end",type=date.fromisoformat,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if not a.db.is_file() or a.start>a.end:
        p.error("Invalid database or date range")
    db=connect_history(a.db)
    try:
        result=audit(db,a.start,a.end)
    finally:
        db.close()
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
