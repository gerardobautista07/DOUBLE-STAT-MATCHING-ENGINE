import unittest
from datetime import date

from sports_probability.baseline import Game, estimate_dd


class TestSportsProbability(unittest.TestCase):
    def setUp(self):
        self.target = date(2026, 12, 30)
        self.games = [Game(str(i), date(2026, 12, i + 1), int(i < 12))
                      for i in range(20)]

    def test_smoothed_baseline(self):
        result = estimate_dd(self.games, target_date=self.target,
                             history_complete=True)
        self.assertAlmostEqual(result["probability"], 13 / 22)
        self.assertFalse(result["calibrated"])
        self.assertTrue(result["conditional_on_playing"])

    def test_no_future_or_same_day_leakage(self):
        games = self.games + [Game("target", self.target, 1),
                              Game("future", date(2026, 12, 31), 1)]
        result = estimate_dd(games, target_date=self.target,
                             history_complete=True)
        self.assertEqual(result["games"], 20)
        self.assertEqual(result["dd"], 12)

    def test_incomplete_history(self):
        self.assertIsNone(estimate_dd(self.games, target_date=self.target)
                          ["probability"])

    def test_small_sample(self):
        self.assertIsNone(estimate_dd(self.games[:5], target_date=self.target,
                                      history_complete=True)["probability"])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            estimate_dd(self.games + self.games[:1], target_date=self.target)

    def test_invalid_dd(self):
        with self.assertRaises(ValueError):
            estimate_dd([Game("bad", date(2026, 12, 1), 2)],
                        target_date=self.target)
