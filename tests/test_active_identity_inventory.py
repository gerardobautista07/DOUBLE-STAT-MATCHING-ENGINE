import unittest
from unittest.mock import patch

from data.nba_players import (
    build_active_identity_inventory,
    build_active_player_catalog,
    get_active_nba_players,
)


NBA_PLAYERS = [
    {"id": 1, "full_name": "Matched Player", "first_name": "Matched", "last_name": "Player"},
    {"id": 2, "full_name": "NBA Only", "first_name": "NBA", "last_name": "Only"},
]
ESPN_PLAYERS = [
    {"name": "Matched Player", "normalized_name": "matchedplayer", "espn_id": "100",
     "espn_team_id": "7", "espn_team_name": "Example Team", "espn_abbreviation": "EX"},
    {"name": "ESPN Only", "normalized_name": "espnonly", "espn_id": "200",
     "espn_team_id": "7", "espn_team_name": "Example Team", "espn_abbreviation": "EX"},
]
TEAMS = {"exampleteam": {"id": 1000, "full_name": "Example Team", "abbreviation": "EX"}}


class TestActiveIdentityInventory(unittest.TestCase):
    @patch("data.nba_players.build_team_crosswalk", return_value=TEAMS)
    def test_union_preserves_both_sources(self, _):
        rows = build_active_identity_inventory(NBA_PLAYERS, ESPN_PLAYERS)
        self.assertEqual(len(rows), 3)
        indexed = {row["full_name"]: row for row in rows}
        self.assertEqual(indexed["Matched Player"]["espn_player_id"], "100")
        self.assertEqual(indexed["Matched Player"]["identity_status"], "NAME_MATCH_PENDING_VERIFICATION")
        self.assertEqual(indexed["NBA Only"]["identity_status"], "NBA_ONLY")
        self.assertIsNone(indexed["NBA Only"]["espn_player_id"])
        self.assertEqual(indexed["ESPN Only"]["identity_status"], "ESPN_ONLY")
        self.assertIsNone(indexed["ESPN Only"]["nba_player_id"])
        self.assertEqual(indexed["ESPN Only"]["espn_player_id"], "200")

    @patch("data.nba_players.build_team_crosswalk", return_value=TEAMS)
    def test_player_catalog_keeps_espn_id(self, _):
        active = get_active_nba_players(NBA_PLAYERS, ESPN_PLAYERS)
        catalog = build_active_player_catalog(active)
        for row in catalog:
            if row["player_id"] == 1:
                self.assertEqual(row["espn_player_id"], "100")
            else:
                self.assertIsNone(row["espn_player_id"])

    @patch("data.nba_players.build_team_crosswalk", return_value=TEAMS)
    def test_duplicate_source_ids_rejected(self, _):
        duplicate = dict(ESPN_PLAYERS[1], espn_id="100")
        with self.assertRaises(RuntimeError):
            build_active_identity_inventory(NBA_PLAYERS, [ESPN_PLAYERS[0], duplicate])
