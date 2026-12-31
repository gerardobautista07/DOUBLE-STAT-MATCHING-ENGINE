"""Read-only diagnostic of strict historical training eligibility."""
from collections import Counter
from datetime import date, timedelta
import argparse
import json
from pathlib import Path
from data.history_store import connect_history
from sports_probability.history_adapter import estimate_season


def audit(db, start, end):
    reasons = Counter()
    seasons = {}
    targets = db.execute("""SELECT espn_player_id,season_end,season_type,game_date
        FROM effective_player_games WHERE game_date BETWEEN ? AND ?
        ORDER BY game_date""",(str(start),str(end))).fetchall()
    for aid,year,kind,day in targets:
        target = date.fromisoformat(day)
        result = estimate_season(db,espn_player_id=aid,season_end=year,
                                 season_type=kind,target_date=target)
        cutoff = str(target-timedelta(days=1))
        coverage = db.execute("""SELECT status FROM season_coverage
            WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?""",
            (aid,year,kind,cutoff)).fetchone()
        if result["probability"] is not None:
            reason = "BASELINE_ELIGIBLE"
        elif result["games"] < 20:
            reason = "FEWER_THAN_20_PRIOR_OBSERVED_GAMES"
        elif coverage is None:
            reason = "NO_EXACT_PRIOR_DAY_COVERAGE"
        elif result["coverage_status"] != "COUNT_RECONCILED":
            reason = "COVERAGE_NOT_RECONCILED"
        elif result["late_review"]:
            reason = "LATE_REVIEW"
        else:
            reason = "OTHER"
        reasons[reason] += 1
        seasons.setdefault(str(year),Counter())[reason] += 1
    return {"targets":len(targets),"exclusive_reasons":dict(reasons),
            "by_season":{k:dict(v) for k,v in seasons.items()},
            "coverage_status_counts":dict(db.execute("SELECT status,COUNT(*) FROM season_coverage GROUP BY status")),
            "point_in_time_verified":False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--start",type=date.fromisoformat,required=True)
    p.add_argument("--end",type=date.fromisoformat,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if not a.db.is_file() or a.start>a.end:
        p.error("Invalid database or date range")
    db=connect_history(a.db)
    try:
        report=audit(db,a.start,a.end)
    finally:
        db.close()
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
