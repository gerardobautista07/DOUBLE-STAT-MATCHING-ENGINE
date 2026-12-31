"""Versioned retrospective release on the reconciled SQLite cohort."""

import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from scipy.special import expit, logit
from sports_probability.bulk_model_pilot import shared_dataset, rolling_features
from sports_probability.calibrated_pilot import run
from sports_probability.calibration import metrics, clip, beta_x


class Release:
    def __init__(self, path):
        from xgboost import XGBClassifier
        from lightgbm import Booster

        path = Path(path)
        self.meta = json.loads((path / "manifest.json").read_text())
        self.winner = self.meta["winner"]
        self.xgb = XGBClassifier(n_jobs=1)
        self.xgb.load_model(str(path / "xgb.json"))
        self.lgb = Booster(model_file=str(path / "lgbm.txt"))

    def predict(self, x):
        model, method = self.winner.rsplit("_", 1)
        params = self.meta["calibrators"][model]
        a = self.xgb.predict_proba(x)[:, 1]
        b = self.lgb.predict(x, num_threads=1)
        p = {"xgboost": a, "lightgbm": b, "ensemble": (a + b) / 2}[model]
        if method == "raw":
            return p
        if method == "beta":
            return expit(beta_x(p) @ params["beta"])
        if method == "isotonic":
            return np.interp(p, *params["isotonic"])
        if method != "sigmoid":
            raise ValueError(method)
        slope, intercept = params["sigmoid"]
        return expit(logit(clip(p)) * slope + intercept)

    def __call__(self, rows, game, cutoff):
        if cutoff + timedelta(days=1) < date.fromisoformat(self.meta["snapshot"]):
            raise ValueError("Model postdates cutoff")
        if game.get("location") not in ("HOME", "AWAY") or game.get(
            "season_type"
        ) not in ("REGULAR", "PLAYOFFS"):
            raise ValueError("Missing fixture context")
        base = (1 + sum(r[5] for r in rows)) / (len(rows) + 2)
        features = rolling_features(
            [r[2:6] for r in rows[-20:]],
            base,
            int(game["location"] == "HOME"),
            int(game["season_type"] == "PLAYOFFS"),
        )
        return dict(
            probability=float(self.predict(np.array([features]))[0]),
            model_version=self.meta["snapshot"] + "/" + self.winner,
            calibrated=not self.winner.endswith("_raw"),
            status="RETROSPECTIVE_MODEL",
        )


def train(db, snapshot, path):
    examples = shared_dataset(db, snapshot)
    path = Path(path)
    report = run(examples, artifact_dir=path)
    file = path / "manifest.json"
    meta = json.loads(file.read_text())
    meta.update(snapshot=snapshot, scope="SQLite reconciled, conditional on playing")
    file.write_text(json.dumps(meta))
    release = Release(path)
    start, end = map(date.fromisoformat, meta["exclusive_ends"][-2:])
    test = [r for r in examples if start <= r[0] < end]
    y = np.array([r[2] for r in test])
    actual = metrics(y, release.predict(np.array([r[1] for r in test])))
    expected = report["results"][release.winner]["retrospective_test"]
    if not np.isclose(actual["brier"], expected["brier"], atol=1e-7):
        raise ValueError("Artifact replay mismatch")
    report.update(
        snapshot=snapshot,
        baseline=metrics(y, np.array([r[3] for r in test])),
        reloaded=actual,
    )
    (path / "evaluation.json").write_text(json.dumps(report, allow_nan=False))
    return report


if __name__ == "__main__":
    import sys
    from data.history_store import connect_history

    with connect_history(sys.argv[1]) as db:
        report = train(db, sys.argv[2], sys.argv[3])
        print(
            report["winner"],
            report["sizes"],
            report["baseline"]["brier"],
            report["reloaded"]["brier"],
        )
