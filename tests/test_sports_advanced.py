import unittest
from sports_probability.advanced_features import summarize


class TestAdvancedSports(unittest.TestCase):
    def test_threshold_distance(self):
        rows = [("2026-12-01",1,24,12,5,1800,1),
                ("2026-12-02",0,22,9,4,1200,0),
                ("2026-12-03",0,18,8,6,None,None)]
        result = summarize(rows)
        self.assertEqual(result["dd_threshold_gap"]["mean"],1)
        self.assertEqual(result["minutes"]["mean"],25)
        self.assertEqual(result["starter"]["mean"],0.5)
        self.assertEqual(result["reb"]["rate_10"],1/3)

    def test_missing_is_not_zero(self):
        result = summarize([("2026-12-01",0,None,None,None,None,None)])
        self.assertEqual(result["sports_games"],0)
        self.assertIsNone(result["pts"]["mean"])
        self.assertIsNone(result["dd_threshold_gap"]["mean"])

    def test_empty(self):
        result = summarize([])
        self.assertEqual(result["games"],0)
        self.assertIsNone(result["minutes"]["std"])
