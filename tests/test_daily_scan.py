import unittest
from engine.daily_scan import scan_active_roster


class DailyScanTests(unittest.TestCase):
    def test_all_players_retained(self):
        players = [{"player_id": str(i)} for i in range(4)]
        def load(player):
            if player["player_id"] == "0":
                return None
            if player["player_id"] == "1":
                raise RuntimeError("source unavailable")
            return {"game_date": "2027-01-01", "context": {},
                    "projections": []}
        result = scan_active_roster(players, load)
        self.assertEqual(result["reported_count"], 4)
        self.assertEqual(result["roster_count"], 4)
        self.assertEqual(result["status_counts"], {
            "NEXT_GAME_UNVERIFIED": 1, "ANALYSIS_ERROR": 1,
            "HISTORY_PENDING": 2})

    def test_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):
            scan_active_roster([{"player_id": "1"}, {"player_id": "1"}],
                               lambda player: None)
