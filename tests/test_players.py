
import unittest
from unittest.mock import patch

import data.nba_players as nba_players


SAMPLE_PLAYERS = [
    {
        "id": 1630173,
        "full_name": "Anthony Edwards",
        "first_name": "Anthony",
        "last_name": "Edwards",
        "team_id": 1610612739,
        "team_name": "Minnesota Timberwolves",
        "team_abbreviation": "MIN",
        "team_source_id": "16",
        "team_source_name": "Minnesota Timberwolves",
        "roster_match_status": "matched",
    },
    {
        "id": 1628983,
        "full_name": "Shai Gilgeous-Alexander",
        "first_name": "Shai",
        "last_name": "Gilgeous-Alexander",
        "team_id": None,
        "team_name": None,
        "team_abbreviation": None,
        "team_source_id": None,
        "team_source_name": None,
        "roster_match_status": "unmatched",
    },
]


class TestNBAPlayers(unittest.TestCase):

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_active_players_are_loaded(self, mock_players):
        result = nba_players.get_active_nba_players()

        self.assertEqual(len(result), 2)
        mock_players.assert_called_once()

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_catalog_preserves_all_player_ids(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        catalog_ids = {
            item["player_id"]
            for item in catalog
        }

        expected_ids = {
            player["id"]
            for player in SAMPLE_PLAYERS
        }

        self.assertEqual(catalog_ids, expected_ids)

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_unmatched_player_is_preserved(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        unmatched = [
            item
            for item in catalog
            if item["player_id"] == 1628983
        ]

        self.assertTrue(unmatched)

        for item in unmatched:
            self.assertIsNone(item["team_id"])
            self.assertIsNone(item["team"])
            self.assertEqual(
                item["roster_match_status"],
                "unmatched",
            )

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_player_entries_have_eight_ciphers(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        for item in catalog:
            self.assertEqual(len(item["gematria"]), 8)

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_double_double_combinations_exist(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        combinations = [
            item
            for item in catalog
            if item["type"] == "full_name_plus_dd"
        ]

        self.assertEqual(len(combinations), 2)

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_matched_player_keeps_nba_team_id(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        anthony = [
            item
            for item in catalog
            if item["player_id"] == 1630173
        ]

        self.assertTrue(anthony)

        for item in anthony:
            self.assertEqual(item["team_id"], 1610612739)
            self.assertEqual(item["team_abbreviation"], "MIN")

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_catalog_validation(self, mock_players):
        result = nba_players.validate_active_player_catalog()

        self.assertFalse(result["valid"])
        self.assertEqual(result["active_players"], 2)
        self.assertEqual(result["matched_players"], 1)
        self.assertEqual(result["unassigned_players"], 1)
        self.assertEqual(result["teams"], 1)
        self.assertEqual(result["duplicate_player_ids"], 0)


if __name__ == "__main__":
    unittest.main()
