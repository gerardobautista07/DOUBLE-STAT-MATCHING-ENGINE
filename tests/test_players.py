
import unittest

from data.nba_players import (
    get_active_nba_players,
    build_active_player_catalog,
    validate_active_player_catalog,
)


class TestNBAPlayers(unittest.TestCase):

    def test_active_players_are_loaded(self):
        players = get_active_nba_players()

        self.assertGreater(len(players), 0)

    def test_catalog_contains_all_active_players(self):
        players = get_active_nba_players()
        catalog = build_active_player_catalog()

        catalog_ids = {
            item["player_id"]
            for item in catalog
        }

        player_ids = {
            player["id"]
            for player in players
        }

        self.assertEqual(catalog_ids, player_ids)

    def test_player_entries_have_eight_ciphers(self):
        catalog = build_active_player_catalog()

        for item in catalog:
            self.assertEqual(len(item["gematria"]), 8)

    def test_double_double_combinations_exist(self):
        catalog = build_active_player_catalog()

        combinations = [
            item for item in catalog
            if item["type"] == "full_name_plus_dd"
        ]

        self.assertGreater(len(combinations), 0)

    def test_catalog_validation(self):
        result = validate_active_player_catalog()

        self.assertTrue(result["valid"])
        self.assertEqual(
            result["active_players"],
            len(get_active_nba_players())
        )


if __name__ == "__main__":
    unittest.main()
