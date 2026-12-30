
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
        "team_name": "Cleveland Cavaliers",
        "team_abbreviation": "CLE",
    },
    {
        "id": 1628983,
        "full_name": "Shai Gilgeous-Alexander",
        "first_name": "Shai",
        "last_name": "Gilgeous-Alexander",
        "team_id": 1610612760,
        "team_name": "Oklahoma City Thunder",
        "team_abbreviation": "OKC",
    },
]


class TestNBAPlayers(unittest.TestCase):

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_active_players_are_loaded(self, mock_players):
        players = nba_players.get_active_nba_players()

        self.assertEqual(len(players), 2)
        mock_players.assert_called_once()

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_catalog_contains_all_active_players(self, mock_players):
        catalog = nba_players.build_active_player_catalog()

        catalog_ids = {
            item["player_id"]
            for item in catalog
        }

        player_ids = {
            player["id"]
            for player in SAMPLE_PLAYERS
        }

        self.assertEqual(catalog_ids, player_ids)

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
            item for item in catalog
            if item["type"] == "full_name_plus_dd"
        ]

        self.assertEqual(len(combinations), 2)

    @patch(
        "data.nba_players.get_active_nba_players",
        return_value=SAMPLE_PLAYERS,
    )
    def test_catalog_validation(self, mock_players):
        result = nba_players.validate_active_player_catalog()

        self.assertFalse(result["valid"])
        self.assertEqual(result["active_players"], 2)
        self.assertEqual(result["teams"], 2)


if __name__ == "__main__":
    unittest.main()
