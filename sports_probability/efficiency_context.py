"""Prior-day exposure efficiency and expected production proxies."""
import numpy as np
from sports_probability.pace import game_pace


def defensive_possessions(sides):
    """Structural check only. Incomplete exposure never cancels raw counts."""
    teams = []
    for rows in sides:
        team = {k: sum(r[k] for r in rows) for k in ("fga","fta","oreb","tov")}
        teams.append(dict(team, complete=True, player_minutes=sum(r["minutes"] for r in rows)))
    return game_pace(teams)["possessions"]


def defensive_rating(games):
    valid = [g for g in games if g.get("possessions")]
    exposure = sum(g["possessions"] for g in valid)
    return dict(estimated_pts_per100=100*sum(g["pts"] for g in valid)/exposure if exposure else None,
                efficiency_games=len(valid))


def enriched_examples(db):
    from sports_probability.contextual_pilot import normalized
    from sports_probability.pace_archive import audit
    from sports_probability.pace_pilot import pace_features
    from sports_probability.possession_efficiency import features
    from sports_probability.pathway_pilot import examples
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
