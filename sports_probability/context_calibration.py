"""Chronological contextual calibration; retrospective, not production."""
import json
import sqlite3
import sys
from datetime import date
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sports_probability.pace_pilot import pace_features
from sports_probability.pathway_pilot import examples

def clip(p):
    return np.clip(p,1e-6,1-1e-6)

def beta_x(p):
    p=clip(p)
    return np.column_stack([np.log(p),-np.log1p(-p),np.ones(len(p))])

def beta_fit(p,y):
    x=beta_x(p)
    def objective(w):
        z=x@w
        return np.mean(np.logaddexp(0,z)-y*z)
    fit=minimize(objective,[1.,1.,0.],bounds=[(0,None),(0,None),(None,None)],method="L-BFGS-B")
    if not fit.success:
        raise RuntimeError(str(fit.message))
    return fit.x

def metrics(y,p):
    p=clip(p)
    bins=[]
    for i in range(10):
        mask=(p>=i/10)&(p<(i+1)/10)
        n=int(mask.sum())
        bins.append(dict(low=i/10,high=(i+1)/10,n=n,
                         predicted=float(p[mask].mean()) if n else None,
                         observed=float(y[mask].mean()) if n else None))
    return dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),
                auc=float(roc_auc_score(y,p)),
                ece=sum(b["n"]*abs(b["predicted"]-b["observed"]) for b in bins if b["n"])/len(y),bins=bins)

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
            def logit(p):
                p=clip(p)
                return np.log(p/(1-p)).reshape(-1,1)
            sig=LogisticRegression(C=1000).fit(logit(pc),ys[1])
            iso=IsotonicRegression(out_of_bounds="clip").fit(pc,ys[1])
            beta=beta_fit(pc,ys[1])
            methods={"raw":(ps,pt),"sigmoid":(sig.predict_proba(logit(ps))[:,1],sig.predict_proba(logit(pt))[:,1]),"isotonic":(iso.predict(ps),iso.predict(pt)),"beta":(expit(beta_x(ps)@beta),expit(beta_x(pt)@beta))}
            for method,(a,b) in methods.items():
                key=name+("_pathways" if pathways else "")+("_pace" if with_pace else "")+"_"+method
                results[key]=dict(selection=metrics(ys[2],a),retrospective_test=metrics(ys[3],b))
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
