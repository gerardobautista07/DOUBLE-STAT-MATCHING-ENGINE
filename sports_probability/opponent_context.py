"""Pregame context from prior completed games only."""
from collections import defaultdict, deque
from itertools import groupby
from datetime import date
import math


from sports_probability.positional_matchup import measures


def aggregate(rs):
    totals = [sum(column) for column in zip(*(measures(r) for r in rs))]
    n,pts,reb,ast,dd = totals[:5]
    return n,dd,pts,reb,ast


def build_context(rows):
    """Normalized played rows: date, game_id, player_id, team, opponent,
    position (optional historical role), minutes, pts, reb, ast.
    Position must be known before the game, not inferred from its outcome.
    """
    rows=sorted(rows,key=lambda r:r["date"])
    players=defaultdict(lambda:deque(maxlen=20))
    defense=defaultdict(lambda:deque(maxlen=20))
    roles=defaultdict(lambda:deque(maxlen=20))
    seen=set()
    for day,group in groupby(rows,key=lambda r:r["date"]):
        if type(day) is not date:
            raise ValueError("Expected date")
        batch=list(group)
        games=defaultdict(list)
        for r in batch:
            key=(r["game_id"],r["player_id"])
            if key in seen:
                raise ValueError("Duplicate player-game")
            seen.add(key)
            if r["team"]==r["opponent"]:
                raise ValueError("Invalid matchup")
            vals=[r[k] for k in ("pts","reb","ast","minutes")]
            if any(not math.isfinite(v) or v<0 for v in vals):
                raise ValueError("Invalid stats")
            games[(r["game_id"],r["opponent"])].append(r)
        def summary(h):
            n=sum(x[0] for x in h)
            return dict(games=len(h),players=n,dd_rate=sum(x[1] for x in h)/n if n else None,
                        pts_allowed=sum(x[2] for x in h)/n if n else None,
                        reb_allowed=sum(x[3] for x in h)/n if n else None,
                        ast_allowed=sum(x[4] for x in h)/n if n else None)
        for r in batch:
            h=players[r["player_id"]]
            recent=list(h)[-10:]
            pos=r.get("position")
            yield dict(game_id=r["game_id"],player_id=r["player_id"],date=day,
                       estimated_minutes=sum(x[1] for x in recent)/len(recent) if recent else None,
                       rest_days=max(0,(day-h[-1][0]).days-1) if h else None,
                       opponent=summary(defense[r["opponent"]]),
                       opponent_position=summary(roles[(r["opponent"],pos)]) if pos else None)
        for (_,opp),rs in games.items():
            defense[opp].append(aggregate(rs))
            by_role=defaultdict(list)
            for r in rs:
                if r.get("position"):
                    by_role[r["position"]].append(r)
            for pos,rr in by_role.items():
                roles[(opp,pos)].append(aggregate(rr))
        for r in batch:
            players[r["player_id"]].append((day,r["minutes"]))
