import unittest
from data.nba_history_crosscheck import CASES, check_game, CLEVELAND, NBA_ID


class NBACrosscheckTests(unittest.TestCase):
    def fixture(self):
        case = CASES[0]
        data = {"game": {"gameId": case[1], "gameStatus": 3, "gameEt": case[2]+"T19:00:00-04:00",
                         "homeTeam": {"teamId": CLEVELAND, "players": [
                             {"personId": NBA_ID, "played": "1", "statistics": {
                                 "points": 34, "reboundsTotal": 2, "assists": 13}}]},
                         "awayTeam": {"teamId": case[3], "players": []}}}
        return case, data

    def test_dd_crosscheck(self):
        case, data = self.fixture()
        result = check_game(data, case)
        self.assertEqual(result["dd"], 1)
        self.assertNotEqual(result["espn_event_id"], result["nba_game_id"])

    def test_wrong_event_rejected(self):
        case, data = self.fixture()
        data["game"]["gameId"] = "other"
        with self.assertRaises(ValueError):
            check_game(data, case)

    def test_dd_disagreement_rejected(self):
        case, data = self.fixture()
        data["game"]["homeTeam"]["players"][0]["statistics"]["assists"] = 9
        with self.assertRaisesRegex(ValueError, "contradice"):
            check_game(data, case)

    def test_dnp_rejected(self):
        case, data = self.fixture()
        data["game"]["homeTeam"]["players"][0]["played"] = "0"
        with self.assertRaisesRegex(ValueError, "Participación"):
            check_game(data, case)
