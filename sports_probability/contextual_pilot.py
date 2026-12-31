"""Retrospective contextual ablation on the staged NBA archive."""
import json
import sqlite3
import sys
from datetime import date
import numpy as np
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from xgboost import XGBClassifier
from sports_probability.opponent_context import build_context
from sports_probability.bulk_model_pilot import dataset


def normalized(db):
    for (payload,) in db.execute("""SELECT r.payload FROM bulk_archive_row r
        WHERE r.family='NBA' AND r.sha256=(SELECT MIN(a.sha256)
        FROM bulk_archive a WHERE a.family=r.family AND a.season_end=r.season_end)"""):
        r=json.loads(payload)
        if r["season_type"] not in ("regular-season","playoffs"):
            continue
        matchup=r["matchup"].split()
        if len(matchup)!=3 or matchup[1] not in ("vs.","@"):
            raise ValueError("Unrecognized matchup")
        minutes=r["min"]
        if ":" in minutes:
            m,s=minutes.split(":")
            minutes=float(m)+float(s)/60
        yield dict(date=date.fromisoformat(r["game_date"][:10]),game_id=r["game_id"],
                   player_id=r["player_id"],team=matchup[0],opponent=matchup[2],
                   minutes=float(minutes),**{k:float(r[k]) for k in ("pts","reb","ast")})


def run(db):
    # Reconstruct original feature order explicitly using the same prior-day rule.
    from collections import defaultdict,deque
    from itertools import groupby
    rows=sorted(normalized(db),key=lambda r:(r["date"],r["player_id"],r["game_id"]))
    context={(r["player_id"],r["game_id"]):r for r in build_context(rows)}
    # Original dataset does not expose keys; derive them with its exact eligibility rule.
    histories=defaultdict(int)
    keys=[]
    for day,group in groupby(rows,key=lambda r:r["date"]):
        batch=list(group)
        for r in batch:
            if histories[r["player_id"]]>=20:
                keys.append((day,r["player_id"],r["game_id"],int(sum(r[k]>=10 for k in ("pts","reb","ast"))>=2)))
        for r in batch:
            histories[r["player_id"]]+=1
    original=dataset(db)
    if len(keys)!=len(original):
        raise ValueError("Dataset alignment mismatch")
    examples=[]
    for (day,pid,gid,dd),(d,f,y,b) in zip(keys,original):
        if day!=d or dd!=y:
            raise ValueError("Dataset alignment mismatch")
        c=context[(pid,gid)]
        extra=[c["estimated_minutes"],c["rest_days"]]+[c["opponent"][k] for k in ("games","players","dd_rate","pts_allowed","reb_allowed","ast_allowed")]
        examples.append((day,f,[np.nan if v is None else v for v in extra],y))
    train=[r for r in examples if r[0]<date(2025,7,1)]
    val=[r for r in examples if date(2025,7,1)<=r[0]<date(2026,7,1)]
    test=[r for r in examples if date(2026,7,1)<=r[0]<date(2026,12,30)]
    result={}
    for name in ("original","contextual"):
        def unpack(rows):
            return np.array([r[1]+(r[2] if name=="contextual" else []) for r in rows]),np.array([r[3] for r in rows])
        model=XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42)
        model.fit(*unpack(train))
        result[name]={}
        for label,group in (("validation",val),("retrospective_test",test)):
            x,y=unpack(group)
            p=model.predict_proba(x)[:,1]
            result[name][label]=dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)))
    return dict(status="RETROSPECTIVE_CONTEXT_ABLATION",fresh_holdout=False,position_included=False,pace_included=False,results=result)


if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=run(db)
    print(json.dumps(report,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
