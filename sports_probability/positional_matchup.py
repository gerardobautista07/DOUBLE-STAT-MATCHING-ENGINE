"""Position-specific allowances from prior games; no current-game outcomes."""
from collections import defaultdict, deque
from itertools import groupby
from datetime import date
import math

POSITIONS=("PG","SG","SF","PF","C")
PAIRS=((0,1),(0,2),(1,2))


def measures(r):
    v=[r[k] for k in ("pts","reb","ast")]
    if any(not math.isfinite(x) or x<0 or x!=int(x) for x in v):
        raise ValueError("Invalid stats")
    hits=[int(v[a]>=10 and v[b]>=10) for a,b in PAIRS]
    return [1,*v,int(any(hits)),*hits]


def position_group(label):
    # ESPN broad labels do not identify individual PG/SG or PF/SF assignments.
    return {"G":"G","PG":"G","SG":"G","F":"F","SF":"F","PF":"F","C":"C"}.get(label)


def profiles(rows, window=20):
    """Rows require verified pregame position weights, or None if unknown.
    Weights represent role exposure and must sum to one.
    """
    if type(window) is not int or window<1:
        raise ValueError("Invalid window")
    history=defaultdict(lambda:deque(maxlen=window))
    seen=set()
    def weights(r):
        w=r.get("position_weights")
        if w is None:
            return {}
        if not w or any(k not in POSITIONS or not math.isfinite(v) or v<=0 for k,v in w.items()) or not math.isclose(sum(w.values()),1):
            raise ValueError("Invalid position weights")
        return w
    def summary(h):
        exposure=sum(x[0] for x in h)
        return dict(games=len(h),exposure=exposure,
                    rates=[sum(x[i] for x in h)/exposure for i in range(1,8)] if exposure else None)
    for day,group in groupby(sorted(rows,key=lambda r:r["date"]),key=lambda r:r["date"]):
        if type(day) is not date:
            raise ValueError("Invalid date")
        batch=list(group)
        updates=defaultdict(lambda:[0.0]*8)
        for r in batch:
            key=(r["game_id"],r["player_id"])
            if key in seen:
                raise ValueError("Duplicate player-game")
            seen.add(key)
            w=weights(r)
            values=measures(r)
            for pos,weight in w.items():
                bucket=updates[(r["game_id"],r["opponent"],pos)]
                for i,m in enumerate(values):
                    bucket[i]+=weight*m
            yield dict(date=day,game_id=r["game_id"],player_id=r["player_id"],
                       position_weights=w,profiles={pos:summary(history[(r["opponent"],pos)]) for pos in POSITIONS},
                       rate_fields=["pts","reb","ast","dd","pts_reb","pts_ast","reb_ast"])
        for (_,opp,pos),values in updates.items():
            history[(opp,pos)].append(values)
