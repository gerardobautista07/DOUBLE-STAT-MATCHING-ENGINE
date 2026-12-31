import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score


def clip(p):
    return np.clip(p, 1e-6, 1 - 1e-6)


def beta_x(p):
    p = clip(p)
    return np.column_stack([np.log(p), -np.log1p(-p), np.ones(len(p))])


def beta_fit(p, y):
    x = beta_x(p)

    def objective(w):
        z = x @ w
        return np.mean(np.logaddexp(0, z) - y * z)

    fit = minimize(
        objective,
        [1.0, 1.0, 0.0],
        bounds=[(0, None), (0, None), (None, None)],
        method="L-BFGS-B",
    )
    if not fit.success:
        raise RuntimeError(str(fit.message))
    return fit.x


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    if (
        p.shape != y.shape
        or p.ndim != 1
        or set(y) != {0, 1}
        or not np.isfinite(p).all()
        or np.any((p < 0) | (p > 1))
    ):
        raise ValueError("Invalid reliability sample")
    bins = []
    for i in range(10):
        mask = (p >= i / 10) & ((p < (i + 1) / 10) | (i == 9))
        n = int(mask.sum())
        bins.append(
            dict(
                low=i / 10,
                high=(i + 1) / 10,
                n=n,
                predicted=float(p[mask].mean()) if n else None,
                observed=float(y[mask].mean()) if n else None,
            )
        )
    return dict(
        brier=float(brier_score_loss(y, p)),
        log_loss=float(log_loss(y, clip(p))),
        auc=float(roc_auc_score(y, p)),
        ece=sum(b["n"] * abs(b["predicted"] - b["observed"]) for b in bins if b["n"])
        / len(y),
        bins=bins,
    )


def compare(pc, ps, pt, labels, *, parameters=None):
    """Fit on calibration only. Selection and evaluation are disjoint."""
    yc, ys, yt = labels

    def logit(p):
        p = clip(p)
        return np.log(p / (1 - p)).reshape(-1, 1)

    sig = LogisticRegression(C=1000).fit(logit(pc), yc)
    iso = IsotonicRegression(out_of_bounds="clip").fit(pc, yc)
    beta = beta_fit(pc, yc)
    if parameters is not None:
        parameters.update(
            sigmoid=[float(sig.coef_[0, 0]), float(sig.intercept_[0])],
            isotonic=[iso.X_thresholds_.tolist(), iso.y_thresholds_.tolist()],
            beta=beta.tolist(),
        )
    methods = {
        "raw": lambda p: p,
        "sigmoid": lambda p: sig.predict_proba(logit(p))[:, 1],
        "isotonic": iso.predict,
        "beta": lambda p: expit(beta_x(p) @ beta),
    }
    return {
        name: dict(
            selection=metrics(ys, fn(ps)), retrospective_test=metrics(yt, fn(pt))
        )
        for name, fn in methods.items()
    }


def reliability_svg(report):
    """Ten equal intervals. Empty intervals are left blank."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320">',
        '<path d="M20 20V300H300L20 300 300 20" fill="none" stroke="gray"/>',
    ]
    for b in report["bins"]:
        if b["n"]:
            x = 20 + 280 * b["predicted"]
            y = 300 - 280 * b["observed"]
            parts.append(
                f'<circle cx="{x}" cy="{y}" r="4" fill="teal"><title>n={b["n"]}</title></circle>'
            )
    return "".join(parts) + "</svg>"
