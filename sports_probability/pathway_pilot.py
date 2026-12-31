"""Retrospective pathway ablation; no target-day statistics in features."""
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
from sports_probability.contextual_pilot import normalized
from sports_probability.opponent_context import build_context
from sports_probability.dd_pathways import joint_pathways

FIELDS=("pts10","reb10","ast10","pts_reb","pts_ast","reb_ast","all_three","dd")

def examples(db, *, keyed=False):
    rows=sorted(normalized(db),key=lambda r:(r["date"],r["player_id"],r["game_id"]))
    context={(r["player_id"],r["game_id"]):r for r in build_context(rows)}
    histories=defaultdict(lambda:deque(maxlen=20))
    totals=defaultdict(lambda:[0,0])
    for day,group in groupby(rows,key=lambda r:r["date"]):
        batch=list(group)
        for r in batch:
            pid=r["player_id"]
            h=histories[pid]
            if len(h)<20: continue
            n,k=totals[pid]
            c=context[(pid,r["game_id"])]
            a=np.array(h)
            f=[(k+1)/(n+2)]
            for window in (5,10,20):
                w=a[-window:]
                f.extend(w.mean(axis=0))
                f.extend(w.std(axis=0))
            f.extend([c["estimated_minutes"],c["rest_days"]])
            f.extend(c["opponent"][key] for key in ("games","players","dd_rate","pts_allowed","reb_allowed","ast_allowed"))
            f=[np.nan if v is None else v for v in f]
            p=joint_pathways([tuple(x[:3]) for x in h])
            y=int(sum(r[key]>=10 for key in ("pts","reb","ast"))>=2)
            example=(day,f,[p[key] for key in FIELDS],y)
            yield (*example,r['game_id'],pid) if keyed else example
        for r in batch:
            v=[r[key] for key in ("pts","reb","ast")]
            y=int(sum(x>=10 for x in v)>=2)
            histories[r["player_id"]].append(v+[y])
            totals[r["player_id"]][0]+=1
            totals[r["player_id"]][1]+=y

def run(db):
    rows=list(examples(db))
    train=[r for r in rows if r[0]<date(2025,7,1)]
    val=[r for r in rows if date(2025,7,1)<=r[0]<date(2026,7,1)]
    test=[r for r in rows if date(2026,7,1)<=r[0]<date(2026,12,30)]
    results={}
    for family in ("xgb","lgbm"):
        for use_pathways in (False,True):
            def unpack(rs):
                return np.array([r[1]+(r[2] if use_pathways else []) for r in rs]),np.array([r[3] for r in rs])
            model=(XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42)
                   if family=="xgb" else LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=.05,n_jobs=2,random_state=42,verbosity=-1))
            model.fit(*unpack(train))
            result={}
            for label,rs in (("validation",val),("retrospective_test",test)):
                x,y=unpack(rs)
                p=model.predict_proba(x)[:,1]
                result[label]=dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)))
            results[family+("_pathways" if use_pathways else "_control")]=result
    return dict(status="RETROSPECTIVE_PATHWAY_ABLATION",fresh_holdout=False,position_included=False,pace_included=False,counts=[len(train),len(val),len(test)],results=results)

if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=run(db)
    print(json.dumps(report,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
