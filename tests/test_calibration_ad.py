import unittest
from datetime import date
from importlib.util import find_spec


@unittest.skipUnless(
    all(find_spec(x) for x in ("sklearn", "lightgbm", "xgboost")), "requirements-sports"
)
class Calibration(unittest.TestCase):
    def test_intervals(self):
        from sports_probability.calibration import metrics, reliability_svg

        m = metrics([0, 1, 1, 0], [0.7, 0.8, 0.9, 1])
        self.assertEqual([b["n"] for b in m["bins"][-3:]], [1, 1, 2])
        self.assertEqual(reliability_svg(m).count("<circle"), 3)
        self.assertIsNone(m["bins"][0]["observed"])
        with self.assertRaises(ValueError):
            metrics([0, 1], [0.5, 1.1])

    def test_models(self):
        from sports_probability.calibrated_pilot import run

        dates = [date(2025, 1, 1), date(2025, 9, 1), date(2026, 2, 1), date(2026, 9, 1)]
        rows = [(d, [i % 5, i % 7], int(i % 3 == 0)) for d in dates for i in range(105)]
        with self.assertRaises(ValueError):
            run(rows[:-105])
        r = run(rows)
        self.assertEqual(len(r["results"]), 12)
        changed = run([(d, x, 1 - y if d == dates[-1] else y) for d, x, y in rows])
        self.assertEqual(r["winner"], changed["winner"])
        for key, v in r["results"].items():
            self.assertEqual(v["selection"], changed["results"][key]["selection"])
