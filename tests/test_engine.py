
import unittest

from data.validation import validate_player_record
from engine.dates import date_analysis
from engine.milestones import build_milestones
from engine.gematria import calculate_gematria


class TestDDEngine(unittest.TestCase):

    def setUp(self):
        self.player = {
            "player_id": "test001",
            "player_name": "Test Player",
            "as_of_date": "2026-12-29",
            "career_dd": 117,
            "season_dd": 10,
            "home_dd": 60,
            "away_dd": 57,
            "opponent_dd": 5,
            "last_dd_date": "2026-12-20",
            "birth_date": "2000-01-15",
            "debut_date": "2018-10-20",
        }

    def test_valid_player_record(self):
        result = validate_player_record(self.player)
        self.assertEqual(result["career_dd"], 117)

    def test_next_milestone(self):
        results = build_milestones(self.player)
        career = next(
            item for item in results
            if item["category"] == "career_dd"
        )
        self.assertEqual(career["next_milestone"], 118)
        self.assertIn("Ordinal", career["next_matches"])

    def test_date_analysis(self):
        result = date_analysis(
            "2000-01-15",
            "2018-10-20",
            "2026-12-29"
        )
        self.assertEqual(result["age_years"], 26)
        self.assertEqual(result["debut_years"], 8)

    def test_invalid_negative_dd(self):
        player = self.player.copy()
        player["career_dd"] = -1

        with self.assertRaises(ValueError):
            validate_player_record(player)

    def test_double_double_gematria(self):
        result = calculate_gematria("DOUBLE DOUBLE")

        self.assertEqual(result["Ordinal"], 118)
        self.assertEqual(result["Reduction"], 46)
        self.assertEqual(result["Reverse Ordinal"], 206)
        self.assertEqual(result["Reverse Reduction"], 62)

    def test_unverified_gematria_systems(self):
        expected = {
            "Ordinal": 118,
            "Reduction": 46,
            "Reverse Ordinal": 206,
            "Reverse Reduction": 62,
            "Sumerian": 708,
            "Satanic": 538,
            "Reverse Satanic": 626,
            "Latin": 562,
        }

        result = calculate_gematria("DOUBLE DOUBLE")

        self.assertEqual(result, expected)

    def test_boston_celtics_gematria(self):
        result = calculate_gematria("BOSTON CELTICS")

        expected = {
            "Ordinal": 156,
            "Reduction": 48,
            "Reverse Ordinal": 195,
            "Reverse Reduction": 78,
            "Sumerian": 936,
            "Satanic": 611,
            "Reverse Satanic": 650,
            "Latin": 562,
        }

        self.assertEqual(result, expected)

    def test_matching_engine(self):
        from engine.matching import match_player

        result = match_player(self.player)

        self.assertEqual(result["player_name"], "Test Player")
        self.assertEqual(len(result["milestones"]), 5)
        self.assertIsInstance(result["matches"], list)
        self.assertEqual(
            result["double_double_gematria"]["Ordinal"],
            118
        )

    def test_nba_source_accepts_valid_record(self):
        from data.nba_source import load_nba_record

        result = load_nba_record(self.player)

        self.assertEqual(result["career_dd"], 117)

    def test_nba_source_rejects_invalid_record(self):
        from data.nba_source import load_nba_record, NBADataSourceError

        player = self.player.copy()
        player["career_dd"] = -1

        with self.assertRaises(NBADataSourceError):
            load_nba_record(player)


if __name__ == "__main__":
    unittest.main()
