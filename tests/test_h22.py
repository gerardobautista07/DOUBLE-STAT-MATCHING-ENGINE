import unittest
import numpy as np
from sports_probability import h22


class PaceExperiment(unittest.TestCase):
    def test_target_box_never_changes_inputs(self):
        fixtures = {"02": {"g": ("a", "b")}, "03": {"next": ("a", "b")}}
        prior = {"01": [("old", ("a", "b"), (96, 102))]}
        actual = {**prior, "02": [("g", ("a", "b"), (120, 125))]}
        before = h22.prior_context(fixtures, prior, 1)
        after = h22.prior_context(fixtures, actual, 1)
        np.testing.assert_equal(before["02", "g"], after["02", "g"])
        np.testing.assert_equal(after["03", "next"], [120, 125])
        keys = [("02", "x", "g"), ("02", "y", "g")]
        values = h22.extensions(keys, np.array([24, np.nan]), after)
        np.testing.assert_equal(values, [[96, 102, 48], [96, 102, np.nan]])
        self.assertFalse(h22.prior_context(fixtures, actual, 20))

    def test_totals_overtime_dnp_and_duplicate(self):
        rows = [
            dict(
                team_id=t,
                opponent_team_id=o,
                athlete_id=t + str(i),
                did_not_play="false",
                **dict(zip(h22.FIELDS, ("20", "5", "2", "3", "53")))
            )
            for t, o in [("1", "2"), ("2", "1")]
            for i in range(5)
        ]
        rows.append(dict(rows[0], athlete_id="99", did_not_play="true", minutes="NA"))
        _, (pace, possessions) = h22.totals(rows)
        self.assertAlmostEqual(possessions, 116)
        self.assertAlmostEqual(pace, 116 * 48 / 53)
        with self.assertRaises(ValueError):
            h22.totals(rows + [rows[0]])
        with self.assertRaises(ValueError):
            h22.totals(rows[1:])

    def test_max_error_over_family(self):
        self.assertEqual(h22.simultaneous(np.array([[0.1, -0.2], [-0.2, 0.1]])), 0.2)
        self.assertEqual(len(set(h22.PAIRS)), 10)

    def test_equal_forecasts_never_pass(self):
        days = np.repeat(np.arange(12), 2)
        y = np.tile([0, 1], 12)
        probs = {a: np.full(len(y), 0.3) for a in ["frozen", "control", *h22.ARMS]}
        report = h22.evaluate(days, y, probs)
        self.assertIsNone(report["provisional_choice"])
        for check in report["contrasts"].values():
            self.assertFalse(check["passes"])
            self.assertEqual(check["simultaneous_log_loss"]["7"], [0, 0])
