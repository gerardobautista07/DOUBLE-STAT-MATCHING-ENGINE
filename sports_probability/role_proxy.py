"""Experimental historical role proxy, not verified pregame positions."""
from collections import defaultdict, deque, Counter
from itertools import groupby

POSITIONS=("PG","SG","SF","PF","C")

def prior_roles(rows,window=20):
    if type(window) is not int or window<1:
        raise ValueError("Invalid window")
    history=defaultdict(lambda:deque(maxlen=window))
    seen=set()
    for day,group in groupby(sorted(rows,key=lambda r:(r["date"],r["player_id"],r["game_id"])),key=lambda r:r["date"]):
        batch=list(group)
        for r in batch:
            key=(r["player_id"],r["game_id"])
            if key in seen:
                raise ValueError("Duplicate player game")
            seen.add(key)
            h=history[r["player_id"]]
            counts=Counter(p for p in h if p in POSITIONS)
            n=sum(counts.values())
            yield dict(date=day,player_id=key[0],game_id=key[1],
                       role_proxy={p:counts[p]/n for p in POSITIONS if counts[p]} if n else None,
                       covered_games=n,prior_games=len(h),pregame_verified=False)
        for r in batch:
            label=str(r.get("position") or "").strip().upper()
            history[r["player_id"]].append(label if label in POSITIONS else None)
