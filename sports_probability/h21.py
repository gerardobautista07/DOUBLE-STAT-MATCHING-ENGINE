"""H.2.1 retrospective development only. See README protocol d06a151."""

from collections import defaultdict, deque, Counter
from itertools import groupby
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sqlite3
import sys

import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier

from sports_probability.bulk_model_pilot import rolling_features
from sports_probability.calibration import clip, metrics
from sports_probability.release import Release

MODEL = Path("models/2026-12-30")
CUTS = ("2025-07-01", "2026-01-01", "2026-07-01")
ARMS = {"M": [0], "R": [1], "MR": [0, 1]}
MEASURES = ("log_loss", "brier", "ece")


def proxies(history):
    """Minutes and starter share from complete prior windows only."""
    result = []
    for index, window, scale in [(0, 5, 60), (1, 10, 1)]:
        values = [r[index] for r in list(history)[-window:]]
        result.append(
            sum(values) / (scale * window)
            if len(values) == window and None not in values
            else np.nan
        )
    return result


def examples(rows, exclusions):
    history = defaultdict(lambda: deque(maxlen=20))
    totals = defaultdict(lambda: [0, 0])
    seen, blocked = set(), set()
    previous = ""
    for day, group in groupby(rows, key=lambda r: r[0]):
        if not previous < day < CUTS[-1]:
            raise ValueError("Unordered day or protected period")
        previous = day
        batch = list(group)
        for (
            _,
            pid,
            event,
            status,
            pts,
            reb,
            ast,
            dd,
            loc,
            phase,
            seconds,
            starter,
        ) in batch:
            if (pid, event) in seen:
                raise ValueError("Duplicate player-game")
            seen.add((pid, event))
            if dd is None:
                blocked.add(pid)
            n, k = totals[pid]
            reason = None
            if status not in ("CERTIFIED", "COUNT_RECONCILED"):
                reason = "coverage"
            elif pid in blocked:
                reason = "incomplete_dd"
            elif n < 20:
                reason = "short_history"
            if reason:
                if day >= CUTS[1]:
                    exclusions[reason] += 1
                continue
            h = history[pid]
            x = rolling_features(
                [r[2:] for r in h],
                (k + 1) / (n + 2),
                int(loc == "HOME"),
                int(phase == "PLAYOFFS"),
            )
            yield (day, pid, event), x, proxies(h), dd
        # No appearance from day D can change any feature for day D.
        for _, pid, _, _, pts, reb, ast, dd, _, _, seconds, starter in batch:
            history[pid].append((seconds, starter, pts, reb, ast, dd))
            totals[pid][0] += 1
            if dd is not None:
                totals[pid][1] += dd


def cohort(db):
    return db.execute(
        """SELECT g.game_date,g.espn_player_id,g.event_id,d.status,
            g.pts,g.reb,g.ast,g.dd,g.location,g.season_type,g.minutes_seconds,g.starter
        FROM dd_snapshot d JOIN sports_dd g
          ON g.espn_player_id=json_extract(d.context,'$.espn_player_id')
        WHERE d.snapshot='2026-12-30' AND d.cutoff='2026-12-29' AND g.game_date<?
        ORDER BY g.game_date,g.espn_player_id,g.event_id""",
        (CUTS[-1],),
    )


def resamples(days, block, draws=5000):
    """Each draw uses the same date multiplicities for every forecast arm."""
    if days < block:
        raise ValueError("Insufficient dates")
    rng = np.random.default_rng(42)
    starts = rng.integers(days, size=(draws, (days + block - 1) // block))
    indices = (starts[:, :, None] + np.arange(block)) % days
    return np.array(
        [np.bincount(row[:days], minlength=days) for row in indices.reshape(draws, -1)],
        dtype=float,
    )


def sampled_metrics(y, p, groups, weights):
    # Sum signed calibration residuals per bin before taking absolute values.
    q = clip(p)
    values = np.column_stack(
        (
            np.ones(len(y)),
            -y * np.log(q) - (1 - y) * np.log1p(-q),
            (p - y) ** 2,
            np.eye(10)[np.minimum((10 * p).astype(int), 9)] * (p - y)[:, None],
        )
    )
    daily = np.zeros((weights.shape[1], values.shape[1]))
    np.add.at(daily, groups, values)
    sums = weights @ daily
    return (
        np.column_stack((sums[:, 1:3], np.abs(sums[:, 3:]).sum(axis=1)))
        / sums[:, 0, None]
    )


def contrast(a, b, draws):
    delta = {k: a[k] - b[k] for k in MEASURES}
    intervals = {
        block: dict(
            zip(MEASURES, np.quantile(sample, [0.025, 0.975], axis=0).T.tolist())
        )
        for block, sample in draws.items()
    }
    passes = (
        delta["log_loss"] <= -0.001
        and delta["brier"] < 0
        and delta["ece"] <= 0.002
        and all(ci["log_loss"][1] < 0 for ci in intervals.values())
    )
    return dict(delta=delta, ci95=intervals, passes=passes)


def compare(days, y, probabilities):
    unique, groups = np.unique(days, return_inverse=True)
    scores = {arm: metrics(y, p) for arm, p in probabilities.items()}
    sampled = {}
    for block in (1, 7):
        w = resamples(len(unique), block)
        sampled[str(block)] = {
            arm: sampled_metrics(y, p, groups, w) for arm, p in probabilities.items()
        }
    checks = {}
    for a, b in [
        ("M", "base"),
        ("R", "base"),
        ("MR", "base"),
        ("MR", "M"),
        ("MR", "R"),
    ]:
        checks[a + "-" + b] = contrast(
            scores[a],
            scores[b],
            {k: matrix[a] - matrix[b] for k, matrix in sampled.items()},
        )
    eligible = [
        arm
        for arm in ARMS
        if all(c["passes"] for name, c in checks.items() if name.startswith(arm + "-"))
    ]
    best = min(
        eligible, key=lambda arm: (scores[arm]["log_loss"], len(arm), arm), default=None
    )
    return dict(metrics=scores, contrasts=checks, development_choice=best)


def candidate(x, z, y, masks, columns, base):
    complete = np.isfinite(z[:, columns]).all(axis=1)
    train, cal, dev = masks
    data = np.column_stack((x, z[:, columns]))
    model = XGBClassifier(
        n_estimators=250, max_depth=4, learning_rate=0.05, n_jobs=2, random_state=42
    )
    # Keep identical training and calibration cohorts. XGBoost handles missing
    # features natively. On inference, abstain from the extension only.
    model.fit(data[train], y[train])

    def logits(mask):
        return logit(clip(model.predict_proba(data[mask])[:, 1])).reshape(-1, 1)

    sigmoid = LogisticRegression(C=1000).fit(logits(cal), y[cal])
    p = sigmoid.predict_proba(logits(dev))[:, 1]
    return np.where(complete[dev], p, base), [int((~complete[m]).sum()) for m in masks]


def reference_cohort(db):
    exclusions = Counter()
    keys, features, extras, labels = zip(*examples(cohort(db), exclusions))
    x, z, y = map(np.asarray, (features, extras, labels))
    days = np.array([k[0] for k in keys])
    masks = [days < CUTS[0], (days >= CUTS[0]) & (days < CUTS[1]), days >= CUTS[1]]
    dev = masks[-1]
    sizes = [int(m.sum()) for m in masks]
    release = Release(MODEL)
    reference = json.loads((MODEL / "evaluation.json").read_text())
    if sizes != reference["sizes"][:3] or release.winner != "xgboost_sigmoid":
        raise ValueError("Different reference cohort or model")
    base = release.predict(x[dev])
    expected = reference["results"][release.winner]["selection"]
    actual = metrics(y[dev], base)
    if any(abs(expected[k] - actual[k]) > 1e-7 for k in MEASURES):
        raise ValueError("Frozen model replay mismatch")
    selected = [k for k, keep in zip(keys, dev) if keep]
    metadata = dict(
        exclusive_ends=CUTS,
        sizes=sizes,
        key_sha256=hashlib.sha256(json.dumps(selected).encode()).hexdigest(),
        dates=len(set(days[dev])),
        players=len({k[1] for k in selected}),
        events=len({k[2] for k in selected}),
        development_exclusions=exclusions,
    )
    return metadata, keys, x, z, y, days, masks, base


def run(db):
    metadata, keys, x, z, y, days, masks, base = reference_cohort(db)
    dev = masks[-1]
    predictions = {"base": base}
    missing = {}
    for arm, columns in ARMS.items():
        predictions[arm], missing[arm] = candidate(x, z, y, masks, columns, base)
    return dict(
        protocol="d06a151",
        **metadata,
        missing=missing,
        additional_abstentions={
            arm: int((~np.isfinite(p)).sum()) for arm, p in predictions.items()
        },
        **compare(days[dev], y[dev], predictions),
    )


def require_suites():
    """Fail closed before opening SQLite, including skipped or empty suites."""
    for command, success in [
        (["unittest", "discover", "-s", "tests", "-v"], r"Ran [1-9]\d* tests? "),
        (["pytest", "tests", "-q", "--disable-warnings"], r"\b[1-9]\d* passed\b"),
    ]:
        result = subprocess.run(
            [sys.executable, "-m", *command],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        output = result.stdout
        if (
            result.returncode
            or not re.search(success, output)
            or re.search(
                r"skipped=|expected failures=|\d+ (skipped|xfailed|xpassed|deselected)",
                output,
            )
        ):
            raise RuntimeError(f"H.2 blocked by {command[0]}\n{output}")
        print(output.strip().splitlines()[-1], file=sys.stderr)


if __name__ == "__main__":
    require_suites()
    db = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        print(json.dumps(run(db), allow_nan=False, indent=2))
    finally:
        db.close()
