import unittest
from collections import Counter
import numpy as np

from sports_probability.calibration import metrics
from sports_probability.h21 import (
    examples,
    proxies,
    resamples,
    sampled_metrics,
    contrast,
    MEASURES,
)


def row(i):
    return (
        f"2026-01-{i:02}",
        "pid",
        str(i),
        "CERTIFIED",
        10,
        5,
        4,
        0,
        "HOME",
        "REGULAR",
        i * 60,
        i % 2,
    )


class Development(unittest.TestCase):
    def test_no_same_day_inputs(self):
        rows = [row(i) for i in range(1, 22)]
        rows.append((*rows[-1][:2], "other", *rows[-1][3:-2], 0, 0))
        counts = Counter()
        first, second = examples(rows, counts)
        self.assertEqual(counts["short_history"], 20)
        self.assertEqual(first[2], [18, 0.5])
        self.assertEqual(first[1:3], second[1:3])
        self.assertEqual(len(first[1]), 27)

    def test_missing_is_not_zero(self):
        h = [(0, 0)] * 10
        self.assertEqual(proxies(h), [0, 0])
        h[-1] = (None, None)
        self.assertTrue(np.isnan(proxies(h)).all())
        self.assertTrue(np.isnan(proxies(h[:4])).all())

    def test_forbidden_rows(self):
        for rows in [[row(1), row(1)], [row(2), row(1)], [("2026-07-01", *row(1)[1:])]]:
            with self.assertRaises(ValueError):
                list(examples(rows, Counter()))

    def test_replicates_are_paired_by_day(self):
        groups = np.repeat(np.arange(9), [1, 3, 2, 1, 2, 1, 1, 2, 1])
        y = np.arange(len(groups)) % 2
        p = np.linspace(0.01, 0.99, len(y))
        for block in (1, 7):
            w = resamples(9, block, 20)
            self.assertTrue((w.sum(axis=1) == 9).all())
            np.testing.assert_equal(w, resamples(9, block, 20))
            samples = sampled_metrics(y, p, groups, w)
            for weights, actual in zip(w, samples):
                idx = np.repeat(np.arange(len(groups)), weights[groups].astype(int))
                expected = metrics(y[idx], p[idx])
                np.testing.assert_allclose(actual, [expected[k] for k in MEASURES])

    def test_acceptance_requires_both_intervals_and_secondary_metrics(self):
        a = dict(log_loss=0.15, brier=0.04, ece=0.005)
        b = dict(log_loss=0.16, brier=0.05, ece=0.004)
        samples = {k: np.full((20, 3), -0.01) for k in ("1", "7")}
        self.assertTrue(contrast(a, b, samples)["passes"])
        for change in [dict(log_loss=0.1599), dict(brier=0.05), dict(ece=0.009)]:
            self.assertFalse(contrast(a | change, b, samples)["passes"])
        samples["7"][-1, 0] = 0.03
        self.assertFalse(contrast(a, b, samples)["passes"])

    def test_training_gate(self):
        from unittest.mock import patch
        from subprocess import CompletedProcess
        from sports_probability.h21 import require_suites

        good = CompletedProcess([], 0, "Ran 2 tests in 0.1s\nOK")
        for code, output in [
            (1, "1 failed"),
            (0, "1 passed, 2 skipped"),
            (0, "no tests ran"),
        ]:
            with patch(
                "sports_probability.h21.subprocess.run",
                side_effect=[good, CompletedProcess([], code, output)],
            ):
                with self.assertRaises(RuntimeError):
                    require_suites()
