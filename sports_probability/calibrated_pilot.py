"""Retrospective calibration experiment; previously viewed test is not fresh."""
import json
import sqlite3
import sys
from datetime import date
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sports_probability.bulk_model_pilot import dataset


def run(examples):
    boundaries=[date(2025,7,1),date(2026,1,1),date(2026,7,1),date(2026,12,30)]
    groups=[[],[],[],[]]
    for row in examples:
        for i,end in enumerate(boundaries):
            if row[0]<end:
                groups[i].append(row)
                break
    def unpack(rows):
        return np.array([r[1] for r in rows]),np.array([r[2] for r in rows])
    train,cal,select,test=map(unpack,groups)
    if any(len(y)<100 or len(set(y))!=2 for x,y in (train,cal,select,test)):
        raise ValueError("Insufficient temporal samples")
    models={"xgboost":XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42),
            "lightgbm":LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=.05,n_jobs=2,random_state=42,verbosity=-1)}
    predictions={}
    for name,m in models.items():
        m.fit(*train)
        predictions[name]=[m.predict_proba(x)[:,1] for x,y in (cal,select,test)]
    predictions["ensemble"]=[(a+b)/2 for a,b in zip(predictions["xgboost"],predictions["lightgbm"])]
    def logit(p):
        p=np.clip(p,1e-6,1-1e-6)
        return np.log(p/(1-p)).reshape(-1,1)
    def metrics(y,p):
        p=np.clip(p,1e-6,1-1e-6)
        bins=[]
        for i in range(10):
            mask=(p>=i/10)&(p<(i+1)/10)
            if mask.any():
                bins.append(dict(n=int(mask.sum()),predicted=float(p[mask].mean()),observed=float(y[mask].mean())))
        return dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)),
                    ece=sum(b["n"]*abs(b["predicted"]-b["observed"]) for b in bins)/len(y),bins=bins)
    results={}
    for name,(pc,ps,pt) in predictions.items():
        sigmoid=LogisticRegression(C=1000).fit(logit(pc),cal[1])
        iso=IsotonicRegression(out_of_bounds="clip").fit(pc,cal[1])
        for method,a,b in (("raw",ps,pt),("sigmoid",sigmoid.predict_proba(logit(ps))[:,1],sigmoid.predict_proba(logit(pt))[:,1]),("isotonic",iso.predict(ps),iso.predict(pt))):
            results[name+"_"+method]={"selection":metrics(select[1],a),"retrospective_test":metrics(test[1],b)}
    winner=min(results,key=lambda k:results[k]["selection"]["brier"])
    return dict(status="RETROSPECTIVE_CALIBRATION_EXPERIMENT",fresh_holdout=False,sizes=[len(g) for g in groups],winner=winner,results=results)


if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report=run(dataset(db))
    print(json.dumps(report,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(report,f,indent=2)
