"""Chronological contextual calibration; retrospective, not production."""
import json
import sqlite3
import sys
from datetime import date
import numpy as np
from sports_probability.calibration import compare
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sports_probability.pace_pilot import pace_features
from sports_probability.pathway_pilot import examples

def run(db):
    pace=pace_features(db)
    groups=[[],[],[],[]]
    for d,f,p,y,g,pid in examples(db,keyed=True):
        for i,end in enumerate((date(2025,7,1),date(2026,1,1),date(2026,7,1),date(2026,12,30))):
            if d<end:
                groups[i].append((f,p,pace.get(g,[np.nan]*4),y))
                break
    ys=[np.array([r[-1] for r in group]) for group in groups]
    if any(len(y)<100 or len(set(y))!=2 for y in ys):
        raise ValueError("Insufficient temporal samples")
    results={}
    for pathways,with_pace in ((False,False),(True,False),(False,True),(True,True)):
        xs=[np.array([f+(p if pathways else [])+(q if with_pace else []) for f,p,q,y in group]) for group in groups]
        predictions={}
        for name,model in (("xgb",XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42)),("lgbm",LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=.05,n_jobs=2,random_state=42,verbosity=-1))):
            model.fit(xs[0],ys[0])
            predictions[name]=[model.predict_proba(x)[:,1] for x in xs[1:]]
        predictions["ensemble"]=[(a+b)/2 for a,b in zip(predictions["xgb"],predictions["lgbm"])]
        for name,(pc,ps,pt) in predictions.items():
            for method,report in compare(pc,ps,pt,ys[1:]).items():
                key=name+("_pathways" if pathways else "")+("_pace" if with_pace else "")+"_"+method
                results[key]=report
    winner=min(results,key=lambda k:results[k]["selection"]["brier"])
    return dict(status="RETROSPECTIVE_CONTEXT_CALIBRATION",fresh_holdout=False,position_included=False,sizes=list(map(len,groups)),winner=winner,results=results)

if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=run(db)
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
    for name,r in report["results"].items():
        print(name,json.dumps({s:{k:v for k,v in m.items() if k!="bins"} for s,m in r.items()}))
