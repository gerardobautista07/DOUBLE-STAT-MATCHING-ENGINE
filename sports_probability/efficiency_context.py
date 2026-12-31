"""Prior-day exposure efficiency and expected production proxies."""
import numpy as np
from sports_probability.contextual_pilot import normalized
from sports_probability.pace_archive import audit
from sports_probability.pace_pilot import pace_features
from sports_probability.possession_efficiency import features
from sports_probability.pathway_pilot import examples

def enriched_examples(db):
    actual={r["game_id"]:r for r in audit(db)["candidates"]}
    def rows():
        for r in normalized(db):
            c=actual.get(r["game_id"])
            yield dict(r,pace48=c["pace48"] if c and c["date"]==r["date"].isoformat() else None)
    efficiency={(r["player_id"],r["game_id"]):r for r in features(rows())}
    pace=pace_features(db)
    for d,f,p,y,g,pid in examples(db,keyed=True):
        e=efficiency[(pid,g)]
        q=pace.get(g,[np.nan]*4)
        extra=[e[k] for k in ("reb_per100","ast_per100","pts_per100","estimated_exposure","covered_games","prior_games")]
        # Existing contextual vector: estimated minutes followed by rest and six opponent fields.
        minutes=f[-8]
        exposure=minutes*q[0]/48
        extra.extend([exposure]+[exposure*v/100 if v is not None else np.nan for v in extra[:3]])
        yield d,f,p,q,[np.nan if v is None else v for v in extra],y
