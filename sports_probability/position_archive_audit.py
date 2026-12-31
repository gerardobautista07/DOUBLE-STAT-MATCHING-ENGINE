"""Audit archived position labels; never certify them as pregame evidence."""
import json
import sqlite3
import sys
from collections import Counter, defaultdict

def audit(db):
    seasons=defaultdict(Counter)
    players=defaultdict(set)
    names=defaultdict(Counter)
    excluded=Counter()
    for year,payload in db.execute("""SELECT r.season_end,r.payload FROM bulk_archive_row r
        WHERE r.family='ESPN' AND r.sha256=(SELECT MIN(a.sha256)
        FROM bulk_archive a WHERE a.family=r.family AND a.season_end=r.season_end)"""):
        r=json.loads(payload)
        if str(r.get("season_type")) not in ("2","3"):
            excluded["other_competition"]+=1
            continue
        if str(r.get("did_not_play","")).lower() not in ("false","0"):
            excluded["dnp_or_unknown"]+=1
            continue
        pid=str(r.get("athlete_id","")).strip()
        if not pid.isdigit():
            excluded["invalid_identity"]+=1
            continue
        label=str(r.get("athlete_position_abbreviation") or "").strip().upper() or "MISSING"
        name=str(r.get("athlete_position_name") or "").strip() or "MISSING"
        seasons[year][label]+=1
        names[label][name]+=1
        if label!="MISSING":
            players[pid].add(label)
    return dict(status="RETROSPECTIVE_POSITION_LABEL_AUDIT",
                pregame_verified=False,competition_verified=False,
                seasons={str(y):dict(c) for y,c in sorted(seasons.items())},
                label_names={k:dict(v) for k,v in names.items()},
                players_with_labels=len(players),
                players_with_multiple_labels=sum(len(v)>1 for v in players.values()),
                excluded=dict(excluded))

if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=audit(db)
    print(json.dumps(report,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
