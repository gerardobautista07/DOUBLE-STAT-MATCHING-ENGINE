"""Retrospective ablation with game-key joins and prior-day pace."""
import json
import sqlite3
import sys
from collections import defaultdict, deque
from itertools import groupby
from datetime import date
import numpy as np
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sports_probability.pace_archive import audit
from sports_probability.pathway_pilot import examples

def pace_features(db):
    candidates={r["game_id"]:r for r in audit(db)["candidates"]}
    games=defaultdict(set)
    for (payload,) in db.execute("""SELECT r.payload FROM bulk_archive_row r
        WHERE r.family='NBA' AND r.sha256=(SELECT MIN(a.sha256)
        FROM bulk_archive a WHERE a.family=r.family AND a.season_end=r.season_end)"""):
        r=json.loads(payload)
        if r["season_type"] in ("regular-season","playoffs"):
            games[(r["game_date"][:10],r["game_id"])].add(r["team_id"])
    history=defaultdict(lambda:deque(maxlen=20))
    out={}
    for day,group in groupby(sorted(games),key=lambda k:k[0]):
        batch=list(group)
        for key in batch:
            ids=sorted(games[key])
            if len(ids)!=2:
                out[key[1]]=[np.nan]*4
                continue
            h=[history[t] for t in ids]
            rates=[sum(x)/len(x) if x else np.nan for x in h]
            out[key[1]]=[sum(rates)/2,abs(rates[0]-rates[1]),min(map(len,h)),max(map(len,h))]
        for key in batch:
            c=candidates.get(key[1])
            if c and c["date"]==day and set(c["team_ids"])==games[key]:
                for t in c["team_ids"]:
                    history[t].append(c["pace48"])
    return out

def run(db):
    pace=pace_features(db)
    rows=[(d,f,p,pace.get(g,[np.nan]*4),y) for d,f,p,y,g,pid in examples(db,keyed=True)]
    groups=[ [r for r in rows if r[0]<date(2025,7,1)],
             [r for r in rows if date(2025,7,1)<=r[0]<date(2026,7,1)],
             [r for r in rows if date(2026,7,1)<=r[0]<date(2026,12,30)] ]
    results={}
    for family in ("xgb","lgbm"):
        for pathways,with_pace in ((False,False),(True,False),(False,True),(True,True)):
            def unpack(rs):
                return np.array([f+(p if pathways else [])+(q if with_pace else []) for _,f,p,q,y in rs]),np.array([r[-1] for r in rs])
            model=(XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42)
                   if family=="xgb" else LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=.05,n_jobs=2,random_state=42,verbosity=-1))
            model.fit(*unpack(groups[0]))
            result={}
            for label,rs in zip(("validation","retrospective_test"),groups[1:]):
                x,y=unpack(rs)
                p=model.predict_proba(x)[:,1]
                result[label]=dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)))
            results[family+("_pathways" if pathways else "")+("_pace" if with_pace else "")]=result
    return dict(status="RETROSPECTIVE_PACE_ABLATION",fresh_holdout=False,official_totals_reconciled=False,position_included=False,counts=list(map(len,groups)),pace_available=sum(int(np.isfinite(r[3][0])) for r in rows),results=results)

if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=run(db)
    print(json.dumps(report,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
