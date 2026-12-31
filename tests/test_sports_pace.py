import unittest
from datetime import date
from sports_probability.pace import game_pace, pregame_pace

def totals(minutes=240):
    return dict(complete=True,fga=90,fta=20,oreb=10,tov=12,player_minutes=minutes)

class TestPace(unittest.TestCase):
    def test_regulation(self):
        r=game_pace([totals(),totals()])
        self.assertAlmostEqual(r["possessions"],100.8)
        self.assertAlmostEqual(r["pace48"],100.8)
    def test_overtime(self):
        r=game_pace([totals(265),totals(265)])
        self.assertAlmostEqual(r["pace48"],100.8*48/53)
    def test_incomplete(self):
        with self.assertRaises(ValueError):
            game_pace([dict(totals(),complete=False),totals()])
        with self.assertRaises(ValueError):
            game_pace([totals(200),totals()])
    def test_prior_day(self):
        def g(day,id):
            return dict(date=date.fromisoformat(day),game_id=id,team_ids=["A","B"],team_totals=[totals(),totals()])
        a,b,c=list(pregame_pace([g("2026-01-01","1"),g("2026-01-01","2"),g("2026-01-02","3")]))
        self.assertIsNone(a["expected_pace"])
        self.assertIsNone(b["expected_pace"])
        self.assertAlmostEqual(c["expected_pace"],100.8)
        self.assertEqual(c["prior_games"],[2,2])
