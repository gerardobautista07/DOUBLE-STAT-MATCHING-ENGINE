"""Retrospective calibration experiment; previously viewed test is not fresh."""

import json
import sqlite3
import sys
from datetime import date
import numpy as np
from sports_probability.calibration import compare
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sports_probability.bulk_model_pilot import dataset


def run(examples, *, artifact_dir=None):
    boundaries = [
        date(2025, 7, 1),
        date(2026, 1, 1),
        date(2026, 7, 1),
        date(2026, 12, 30),
    ]
    groups = [[], [], [], []]
    for row in examples:
        for i, end in enumerate(boundaries):
            if row[0] < end:
                groups[i].append(row)
                break

    def unpack(rows):
        return np.array([r[1] for r in rows]), np.array([r[2] for r in rows])

    train, cal, select, test = map(unpack, groups)
    if any(len(y) < 100 or len(set(y)) != 2 for x, y in (train, cal, select, test)):
        raise ValueError("Insufficient temporal samples")
    models = {
        "xgboost": XGBClassifier(
            n_estimators=250, max_depth=4, learning_rate=0.05, n_jobs=2, random_state=42
        ),
        "lightgbm": LGBMClassifier(
            n_estimators=250,
            num_leaves=31,
            learning_rate=0.05,
            n_jobs=2,
            random_state=42,
            verbosity=-1,
        ),
    }
    predictions = {}
    for name, m in models.items():
        m.fit(*train)
        predictions[name] = [m.predict_proba(x)[:, 1] for x, y in (cal, select, test)]
    predictions["ensemble"] = [
        (a + b) / 2 for a, b in zip(predictions["xgboost"], predictions["lightgbm"])
    ]
    results = {}
    parameters = {}
    for name, probs in predictions.items():
        for method, report in compare(
            *probs,
            (cal[1], select[1], test[1]),
            parameters=parameters.setdefault(name, {})
        ).items():
            results[name + "_" + method] = report
    winner = min(results, key=lambda k: results[k]["selection"]["brier"])
    if artifact_dir is not None:
        from pathlib import Path
        from sports_probability.calibration import reliability_svg
        from importlib.metadata import version

        path = Path(artifact_dir)
        path.mkdir(parents=True, exist_ok=False)
        models["xgboost"].save_model(str(path / "xgb.json"))
        models["lightgbm"].booster_.save_model(str(path / "lgbm.txt"))
        manifest = dict(
            schema=1,
            retrospective=True,
            winner=winner,
            calibrators=parameters,
            features=train[0].shape[1],
            exclusive_ends=list(map(str, boundaries)),
            packages={
                lib: version(lib) for lib in ("scikit-learn", "lightgbm", "numpy")
            },
        )
        manifest["packages"]["xgboost"] = __import__("xgboost").__version__
        (path / "manifest.json").write_text(json.dumps(manifest, allow_nan=False))
        for key, r in results.items():
            (path / (key + ".svg")).write_text(reliability_svg(r["retrospective_test"]))
    return dict(
        status="RETROSPECTIVE_CALIBRATION_EXPERIMENT",
        fresh_holdout=False,
        sizes=[len(g) for g in groups],
        winner=winner,
        results=results,
    )


if __name__ == "__main__":
    with sqlite3.connect(sys.argv[1]) as db:
        report = run(dataset(db))
    print(json.dumps(report, indent=2))
    with open(sys.argv[2], "w") as f:
        json.dump(report, f, indent=2)
