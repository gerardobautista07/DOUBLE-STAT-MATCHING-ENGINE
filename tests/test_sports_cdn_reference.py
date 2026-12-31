import unittest
from sports_probability.cdn_reference import player_evidence

class TestCDNReference(unittest.TestCase):
    def setUp(self):
        self.player = {"personId":123,"played":"1","statistics":{"points":20,"reboundsTotal":10,"assists":3}}
        self.game = {"gameId":"0022400001","gameStatus":3,"gameTimeUTC":"2024-10-22T23:00:00Z",
                     "homeTeam":{"teamId":1,"players":[self.player]},
                     "awayTeam":{"teamId":2,"players":[]}}
    def evidence(self):
        return player_evidence({"game":self.game},game_id="0022400001",nba_player_id=123)
    def test_dd(self):
        self.assertEqual(self.evidence()["dd"],1)
        self.assertFalse(self.evidence()["season_complete"])
    def test_no_dd(self):
        self.player["statistics"]["reboundsTotal"]=9
        self.assertEqual(self.evidence()["dd"],0)
    def test_dnp(self):
        self.player["played"]="0"
        self.assertIsNone(self.evidence())
    def test_not_final(self):
        self.game["gameStatus"]=2
        with self.assertRaises(ValueError):
            self.evidence()
    def test_wrong_identity(self):
        self.player["personId"]=456
        with self.assertRaises(ValueError):
            self.evidence()
    def test_invalid_stats(self):
        self.player["statistics"]["points"]=-1
        with self.assertRaises(ValueError):
            self.evidence()
