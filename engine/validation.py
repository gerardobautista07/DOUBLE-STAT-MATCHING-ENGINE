"""Exploratory controls. Preserve all appearances, including DD negatives."""

import json
import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

FLAGS = ("primary", "direct", "bridges", "S", "A+", "A", "B", "C")


def evaluate(rows, seed=42, iterations=999):
    eligible = [r for r in rows if "baseline" in r]
    if len({(r["player"], r["event"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate appearance")
    periods = sorted({r["day"][:7] for r in eligible})
    if len(periods) != 2:
        raise ValueError("Two disjoint monthly blocks required")
    y = np.array([r["dd"] for r in eligible])
    p = np.array([r["baseline"] for r in eligible])
    flags = np.array(
        [
            [r[k] if k in FLAGS[:3] else r["grade"] == k for k in FLAGS]
            for r in eligible
        ],
        dtype=float,
    )
    earlier = np.array([r["day"][:7] == periods[0] for r in eligible])
    rng = np.random.default_rng(seed)
    blocks = {}
    for i, r in enumerate(eligible):
        blocks.setdefault((r["day"], int(p[i] * 20)), []).append(i)
    groups = [np.array(g) for g in blocks.values() if len(g) > 1]
    hits = y @ flags
    controls = []
    for _ in range(iterations):
        shuffled = y.copy()
        for g in groups:
            shuffled[g] = rng.permutation(y[g])
        controls.append(shuffled @ flags)
    null = np.asarray(controls)
    center = null.mean(axis=0)
    tails = (1 + (np.abs(null - center) >= np.abs(hits - center)).sum(axis=0)) / (
        iterations + 1
    )

    def rates(mask):
        n = int(mask.sum())
        return dict(
            n=n,
            dd=int(y[mask].sum()),
            non_dd=int(n - y[mask].sum()),
            signal_rate=(
                {key: float(v) for key, v in zip(FLAGS, flags[mask].mean(axis=0))}
                if n
                else None
            ),
        )

    def brier(features):
        m = LogisticRegression(max_iter=1000).fit(features[earlier], y[earlier])
        return float(
            brier_score_loss(y[~earlier], m.predict_proba(features[~earlier])[:, 1])
        )

    base = logit(p)[:, None]
    return dict(
        scope="RETROSPECTIVE_EXPLORATORY_ACTIVE_ROSTER",
        total=len(rows),
        excluded=len(rows) - len(y),
        periods={periods[0]: rates(earlier), periods[1]: rates(~earlier)},
        positive=rates(y == 1),
        negative=rates(y == 0),
        brier_later=dict(
            historical=float(brier_score_loss(y[~earlier], p[~earlier])),
            refit=brier(base),
            refit_plus_signals=brier(np.column_stack([base, flags])),
        ),
        permutations=iterations,
        seed=seed,
        controls={
            key: dict(
                actual=int(hits[i]),
                expected=float(center[i]),
                p_bonferroni=float(min(1, tails[i] * len(FLAGS))),
            )
            for i, key in enumerate(FLAGS)
        },
    )


if __name__ == "__main__":
    import sys

    with open(sys.argv[1]) as f:
        print(json.dumps(evaluate([json.loads(line) for line in f]), indent=2))
