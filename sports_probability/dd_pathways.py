"""Joint empirical threshold distribution for PTS, REB, AST."""
import math
from collections import Counter

def joint_pathways(history, *, half_life=10):
    """Chronologically ordered prior-game triples; no target-game data."""
    if not math.isfinite(half_life) or half_life <= 0:
        raise ValueError("Invalid half life")
    rows=list(history)
    counts=Counter()
    for i,row in enumerate(rows):
        if len(row)!=3 or any(not math.isfinite(x) or x<0 or x!=int(x) for x in row):
            raise ValueError("Invalid PTS/REB/AST triple")
        state=tuple(int(x>=10) for x in row)
        counts[state]+=2**(-(len(rows)-1-i)/half_life)
    total=sum(counts.values())
    if not total:
        return {"status":"INSUFFICIENT_HISTORY","games":0}
    def rate(predicate):
        return sum(w for s,w in counts.items() if predicate(s))/total
    return {
        "status":"EXPERIMENTAL" if len(rows)>=20 else "INSUFFICIENT_HISTORY",
        "games":len(rows),
        "conditional_on_playing":True,
        "calibrated":False,
        "pts10":rate(lambda s:s[0]),
        "reb10":rate(lambda s:s[1]),
        "ast10":rate(lambda s:s[2]),
        "pts_reb":rate(lambda s:s[0] and s[1]),
        "pts_ast":rate(lambda s:s[0] and s[2]),
        "reb_ast":rate(lambda s:s[1] and s[2]),
        "all_three":rate(lambda s:all(s)),
        "dd":rate(lambda s:sum(s)>=2),
        "states":{"".join(map(str,s)):counts[s]/total for s in counts},
    }
