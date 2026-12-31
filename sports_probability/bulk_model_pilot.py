"""Experimental archive-only benchmark; no production probabilities."""
import json
import sqlite3
import sys
from collections import defaultdict, deque
from datetime import date
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier


def dataset(db):
    rows = db.execute("""SELECT r.payload FROM bulk_archive_row r
        WHERE r.family='NBA' AND r.sha256=(SELECT MIN(a.sha256)
        FROM bulk_archive a WHERE a.family=r.family AND a.season_end=r.season_end)""")
    games = []
    seen = set()
    for (payload,) in rows:
        r = json.loads(payload)
        if r["season_type"] not in ("regular-season","playoffs"):
            continue
        key = (r["player_id"],r["game_id"])
        if key in seen:
            raise ValueError("Duplicate NBA player-game")
        seen.add(key)
        day = date.fromisoformat(r["game_date"][:10])
        v = [float(r[k]) for k in ("pts","reb","ast")]
        if any(not np.isfinite(x) or x<0 or not x.is_integer() for x in v):
            raise ValueError("Invalid statistics")
        games.append((day,key[0],key[1],v,int(sum(x>=10 for x in v)>=2),
                      int(" vs. " in r["matchup"]),int(r["season_type"]=="playoffs")))
    return rolling_examples(games)


def shared_dataset(db, snapshot):
    """Reconciled retrospective inputs only. Stop a prefix at its first missing label."""
    from data.sports_inputs import prepare
    prepare(db)
    rows=db.execute("""SELECT g.game_date,g.espn_player_id,g.event_id,
        g.pts,g.reb,g.ast,g.dd,g.location,g.season_type
        FROM dd_snapshot d JOIN sports_dd g
        ON g.espn_player_id=json_extract(d.context,'$.espn_player_id')
        WHERE d.snapshot=? AND d.status IN ('CERTIFIED','COUNT_RECONCILED')
        AND g.game_date<=d.cutoff AND d.cutoff<d.snapshot
        ORDER BY g.game_date,g.event_id""",(date.fromisoformat(snapshot).isoformat(),))
    games=[]
    blocked=set()
    seen=set()
    for day,pid,event,pts,reb,ast,label,loc,phase in rows:
        if (pid,event) in seen:
            raise ValueError("Duplicate player-game")
        seen.add((pid,event))
        if label is None:
            blocked.add(pid)
        if pid not in blocked:
            games.append((date.fromisoformat(day),pid,event,[pts,reb,ast],label,
                          int(loc=="HOME"),int(phase=="PLAYOFFS")))
    return rolling_examples(games)


def rolling_features(history,baseline,home,playoffs):
    if len(history)<20:
        raise ValueError("Insufficient history")
    a=np.array(history)
    features=[baseline,home,playoffs]
    for window in (5,10,20):
        w=a[-window:]
        features.extend(w.mean(axis=0))
        features.extend(w.std(axis=0))
    return features


def rolling_examples(games):
    games.sort()
    histories = defaultdict(lambda:deque(maxlen=20))
    totals = defaultdict(lambda:[0,0])
    examples = []
    from itertools import groupby
    for day, group in groupby(games,key=lambda g:g[0]):
        batch=list(group)
        for _,pid,gid,v,dd,home,playoffs in batch:
            h=histories[pid]
            n,k=totals[pid]
            if len(h)<20:
                continue
            baseline=(k+1)/(n+2)
            features=rolling_features(h,baseline,home,playoffs)
            examples.append((day,features,dd,baseline))
        for _,pid,gid,v,dd,home,playoffs in batch:
            histories[pid].append(v+[dd])
            totals[pid][0]+=1
            totals[pid][1]+=dd
    return examples


def benchmark(examples):
    train=[r for r in examples if r[0]<date(2025,7,1)]
    val=[r for r in examples if date(2025,7,1)<=r[0]<date(2026,7,1)]
    test=[r for r in examples if date(2026,7,1)<=r[0]<=date(2026,12,29)]
    def unpack(rows):
        return np.array([r[1] for r in rows]),np.array([r[2] for r in rows])
    x,y=unpack(train)
    models={
        "logistic":make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)),
        "xgboost":XGBClassifier(n_estimators=250,max_depth=4,learning_rate=.05,n_jobs=2,random_state=42),
        "lightgbm":LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=.05,n_jobs=2,random_state=42,verbosity=-1)}
    def metrics(y,p):
        return dict(brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)))
    report={"status":"EXPERIMENTAL_UNCALIBRATED","sizes":dict(train=len(train),validation=len(val),test=len(test)),"models":{}}
    for name,model in models.items():
        model.fit(x,y)
        report["models"][name]={}
        for label,rows in (("validation",val),("test",test)):
            xx,yy=unpack(rows)
            report["models"][name][label]=metrics(yy,model.predict_proba(xx)[:,1])
    report["models"]["historical_baseline"]={label:metrics(unpack(rows)[1],[r[3] for r in rows]) for label,rows in (("validation",val),("test",test))}
    report["validation_winner"]=min(report["models"],key=lambda n:report["models"][n]["validation"]["brier"])
    return report


if __name__=="__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        result=benchmark(dataset(db))
    print(json.dumps(result,indent=2))
    with open(sys.argv[2],"w") as f:
        json.dump(result,f,indent=2)
