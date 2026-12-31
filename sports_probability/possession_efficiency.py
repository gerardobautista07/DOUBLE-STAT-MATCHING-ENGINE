"""Exposure-adjusted historical rates; estimated, not tracked possessions."""
from collections import defaultdict, deque
from itertools import groupby
import math

def features(rows, window=20):
    """Rows contain date, player_id, game_id, minutes, pts, reb, ast,
    and historical game pace48 (None if unavailable)."""
    if type(window) is not int or window<1:
        raise ValueError("Invalid window")
    history=defaultdict(lambda:deque(maxlen=window))
    seen=set()
    for day,group in groupby(sorted(rows,key=lambda r:r["date"]),key=lambda r:r["date"]):
        batch=list(group)
        for r in batch:
            key=(r["player_id"],r["game_id"])
            if key in seen:
                raise ValueError("Duplicate player-game")
            seen.add(key)
            h=[x for x in history[key[0]] if x is not None]
            exposure=sum(x[0] for x in h)
            yield dict(date=day,player_id=key[0],game_id=key[1],
                       prior_games=len(history[key[0]]),covered_games=len(h),
                       estimated_exposure=exposure,
                       **{k+"_per100":100*sum(x[i] for x in h)/exposure if exposure else None
                          for i,k in enumerate(("pts","reb","ast"),1)})
        for r in batch:
            m=r["minutes"]
            p=r.get("pace48")
            v=[r[k] for k in ("pts","reb","ast")]
            if any(not math.isfinite(x) or x<0 for x in [m,*v]):
                raise ValueError("Invalid historical stats")
            if p is not None and (not math.isfinite(p) or p<=0):
                raise ValueError("Invalid pace")
            history[r["player_id"]].append((m*p/48,*v) if p is not None and m>0 else None)
