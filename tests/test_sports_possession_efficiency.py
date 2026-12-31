import unittest
from datetime import date
from sports_probability.possession_efficiency import features

def row(day, gid, minutes=24, pace=100, reb=10):
    return dict(date=date.fromisoformat(day),player_id="A",game_id=gid,
                minutes=minutes,pace48=pace,pts=12,reb=reb,ast=5)

class TestPossessionEfficiency(unittest.TestCase):
    def test_weighted_exposure(self):
        a,b,c=list(features([row("2026-01-01","1"),
                             row("2026-01-02","2",48,100,5),
                             row("2026-01-03","3")]))
        self.assertIsNone(a["reb_per100"])
        self.assertAlmostEqual(b["reb_per100"],20)
        self.assertAlmostEqual(c["reb_per100"],10)
        self.assertEqual(c["covered_games"],2)
    def test_same_day(self):
        a,b=list(features([row("2026-01-01","1"),row("2026-01-01","2")]))
        self.assertIsNone(a["ast_per100"])
        self.assertIsNone(b["ast_per100"])
    def test_missing_pace(self):
        a,b=list(features([row("2026-01-01","1",pace=None),row("2026-01-02","2")]))
        self.assertEqual(b["prior_games"],1)
        self.assertEqual(b["covered_games"],0)
        self.assertIsNone(b["reb_per100"])
    def test_duplicate(self):
        r=row("2026-01-01","1")
        with self.assertRaises(ValueError):
            list(features([r,r]))
    def test_invalid(self):
        with self.assertRaises(ValueError):
            list(features([row("2026-01-01","1",pace=-1)]))
