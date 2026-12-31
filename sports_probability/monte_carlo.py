"""Experimental joint empirical bootstrap, conditional on playing."""
import numpy as np


def simulate_dd(history, *, draws=20000, seed=42, half_life=10):
    """History is chronological prior-game PTS, REB, AST triples."""
    a=np.asarray(history,dtype=float)
    if a.ndim!=2 or a.shape[1]!=3 or len(a)<20:
        raise ValueError("At least 20 prior games with three statistics required")
    if not np.isfinite(a).all() or (a<0).any() or (a!=np.floor(a)).any():
        raise ValueError("Invalid statistics")
    if type(draws)!=int or not 1000<=draws<=1000000:
        raise ValueError("Invalid simulation count")
    if not np.isfinite(half_life) or half_life<=0:
        raise ValueError("Invalid half-life")
    weights=2.0**(-np.arange(len(a)-1,-1,-1)/half_life)
    weights/=weights.sum()
    labels=(a>=10).sum(axis=1)>=2
    rng=np.random.default_rng(seed)
    sample=rng.choice(len(a),size=draws,p=weights)
    p=float(labels[sample].mean())
    exact=float(weights@labels)
    return dict(probability=p,exact_weighted_rate=exact,draws=draws,
                effective_history=float(1/(weights@weights)),
                simulation_standard_error=float(np.sqrt(exact*(1-exact)/draws)),
                conditional_on_playing=True,calibrated=False,
                status="EXPERIMENTAL_EMPIRICAL_BOOTSTRAP")
