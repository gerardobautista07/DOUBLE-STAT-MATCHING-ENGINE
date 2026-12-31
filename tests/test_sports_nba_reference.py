import unittest
from datetime import date
from sports_probability.nba_reference import season_gp


class TestNBAReference(unittest.TestCase):
    def setUp(self):
        self.row = {"PLAYER_ID":123,"SEASON_ID":"2024-25","TEAM_ID":1,"GP":42}
        self.payload = {"SeasonTotalsRegularSeason":[self.row],
                        "SeasonTotalsPostSeason":[]}

    def get(self, **kwargs):
        args = dict(nba_player_id=123,season_end=2025,
                    season_type="REGULAR",cutoff=date(2025,8,1))
        args.update(kwargs)
        return season_gp(self.payload,**args)

    def test_single_team(self):
        self.assertEqual(self.get()["expected_games"],42)

    def test_traded_player(self):
        self.payload["SeasonTotalsRegularSeason"].extend([
            dict(self.row,TEAM_ID=2,GP=20),
            dict(self.row,TEAM_ID=0,GP=62)])
        self.assertEqual(self.get()["expected_games"],62)

    def test_ambiguous(self):
        self.payload["SeasonTotalsRegularSeason"].append(dict(self.row,TEAM_ID=2))
        with self.assertRaises(ValueError):
            self.get()

    def test_identity(self):
        with self.assertRaises(ValueError):
            self.get(nba_player_id=456)

    def test_partial_season(self):
        with self.assertRaises(ValueError):
            self.get(cutoff=date(2025,1,1))

    def test_missing_playoffs(self):
        self.assertIsNone(self.get(season_type="PLAYOFFS"))

    def test_invalid_gp(self):
        self.row["GP"]=-1
        with self.assertRaises(ValueError):
            self.get()
