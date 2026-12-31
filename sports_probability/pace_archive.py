"""Retrospective pace candidates; minute checks are not official reconciliation."""
import json
import sqlite3
import sys
from collections import defaultdict, Counter
from datetime import date
from sports_probability.pace import game_pace

def audit(db):
    games=defaultdict(list)
    for (payload,) in db.execute("""SELECT r.payload FROM bulk_archive_row r
        WHERE r.family='NBA' AND r.sha256=(SELECT MIN(a.sha256)
        FROM bulk_archive a WHERE a.family=r.family AND a.season_end=r.season_end)"""):
        r=json.loads(payload)
        if r["season_type"] in ("regular-season","playoffs"):
            games[r["game_id"]].append(r)
    counts=Counter()
    candidates=[]
    for gid,rows in games.items():
        try:
            if len({r["player_id"] for r in rows})!=len(rows):
                raise ValueError("duplicate")
            days={date.fromisoformat(r["game_date"][:10]) for r in rows}
            if len(days)!=1:
                raise ValueError("date")
            teams=defaultdict(list)
            for r in rows:
                teams[r["team_id"]].append(r)
            if len(teams)!=2:
                raise ValueError("teams")
            totals=[]
            for tid,rs in sorted(teams.items()):
                def minutes(r):
                    v=str(r["min"])
                    if ":" in v:
                        m,s=v.split(":")
                        return float(m)+float(s)/60
                    return float(v)
                t={k:sum(float(r[k]) for r in rs) for k in ("fga","fta","oreb","tov")}
                t["player_minutes"]=sum(minutes(r) for r in rs)
                # Provisional structural completeness, not external certification.
                t["complete"]=True
                totals.append(t)
            pace=game_pace(totals)
            candidates.append(dict(game_id=gid,date=next(iter(days)).isoformat(),team_ids=sorted(teams),**pace))
            counts["structural_candidate"]+=1
        except (ValueError,TypeError,KeyError,OverflowError):
            counts["rejected"]+=1
    return dict(status="RETROSPECTIVE_STRUCTURAL_AUDIT",official_totals_reconciled=False,games=len(games),counts=dict(counts),candidates=candidates)

if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=audit(db)
    with open(sys.argv[2],"w") as f:
        json.dump(report,f)
    print(json.dumps({k:v for k,v in report.items() if k!="candidates"},indent=2))
