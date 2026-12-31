"""Approximate possessions from complete team box scores, prior-day only."""
from collections import defaultdict, deque
from itertools import groupby
import math

def game_pace(teams):
    if len(teams)!=2:
        raise ValueError("Two complete team totals required")
    estimates=[]
    durations=[]
    for t in teams:
        if not t.get("complete"):
            raise ValueError("Unverified team totals")
        fga,fta,oreb,tov,minutes=(t[k] for k in ("fga","fta","oreb","tov","player_minutes"))
        if any(not math.isfinite(x) or x<0 for x in (fga,fta,oreb,tov,minutes)):
            raise ValueError("Invalid team totals")
        duration=minutes/5
        if duration<47.5 or abs(duration-(48+5*max(0,round((duration-48)/5))))>.5:
            raise ValueError("Invalid game duration")
        estimates.append(fga+.44*fta-oreb+tov)
        durations.append(duration)
    if abs(durations[0]-durations[1])>.5 or min(estimates)<=0:
        raise ValueError("Inconsistent team totals")
    possessions=sum(estimates)/2
    return {"possessions":possessions,"pace48":possessions*48/(sum(durations)/2)}

def pregame_pace(games, window=20):
    """Games: date, game_id, two team IDs, verified team totals."""
    if type(window) is not int or window<1:
        raise ValueError("Invalid window")
    history=defaultdict(lambda:deque(maxlen=window))
    seen=set()
    for day,group in groupby(sorted(games,key=lambda g:g["date"]),key=lambda g:g["date"]):
        batch=list(group)
        updates=[]
        for g in batch:
            ids=g["team_ids"]
            if len(ids)!=2 or ids[0]==ids[1] or g["game_id"] in seen:
                raise ValueError("Invalid or duplicate game")
            seen.add(g["game_id"])
            h=[history[t] for t in ids]
            rates=[sum(x)/len(x) if x else None for x in h]
            yield {"game_id":g["game_id"],"date":day,"team_ids":ids,
                   "prior_games":[len(x) for x in h],"team_pace":rates,
                   "expected_pace":sum(rates)/2 if all(x is not None for x in rates) else None}
            if g.get("team_totals") is not None:
                updates.append((ids,game_pace(g["team_totals"])["pace48"]))
        for ids,pace in updates:
            for t in ids:
                history[t].append(pace)
