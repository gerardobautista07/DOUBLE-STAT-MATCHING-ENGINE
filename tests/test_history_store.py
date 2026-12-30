import unittest

from data.history_store import connect_history, save_inventory, store_season


class HistoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        save_inventory(self.db, "2026-12-29", [
            {"nba_player_id": 2544, "espn_player_id": "1966", "full_name": "LeBron",
             "identity_status": "NAME_MATCH_PENDING_VERIFICATION"},
            {"nba_player_id": 123, "espn_player_id": None, "full_name": "NBA only",
             "identity_status": "NBA_ONLY"},
            {"nba_player_id": None, "espn_player_id": "456", "full_name": "ESPN only",
             "identity_status": "ESPN_ONLY"},
        ])

    def tearDown(self):
        self.db.close()

    def row(self, event, day, dd):
        return {"event_id": event, "game_date": day, "game_timestamp": day+"T20:00:00-05:00",
                "season_end": 2018, "season_type": "REGULAR", "espn_player_id": "1966",
                "team_id": "5", "opponent_id": "2", "location": "HOME", "dd": dd,
                "source": "ESPN_BOXSCORE"}

    def test_inventory_retains_unmatched(self):
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM active_inventory").fetchone()[0], 3)

    def test_dd_and_no_dd_idempotence(self):
        rows = [self.row("a", "2017-12-01", 1), self.row("b", "2017-12-02", 0)]
        for _ in range(2):
            result = store_season(self.db, "1966", 2018, "REGULAR", "2018-04-12",
                                  rows, 2, "fixture reference")
            self.assertEqual(result["status"], "COUNT_RECONCILED")
        self.assertEqual(tuple(self.db.execute("SELECT COUNT(*),SUM(dd) FROM player_games").fetchone()), (2,1))

    def test_partial_not_certified(self):
        result = store_season(self.db, "1966", 2018, "REGULAR", "2018-04-12",
                              [self.row("a", "2017-12-01", 1)], 2, "fixture reference")
        self.assertEqual(result["status"], "PARTIAL")

    def test_inactive_id_rejected(self):
        with self.assertRaisesRegex(ValueError, "inventario activo"):
            store_season(self.db, "999", 2018, "REGULAR", "2018-04-12", [])

    def test_conflict_rolls_back(self):
        row = self.row("a", "2017-12-01", 1)
        store_season(self.db, "1966", 2018, "REGULAR", "2018-04-12", [row])
        with self.assertRaisesRegex(ValueError, "Conflicto"):
            store_season(self.db, "1966", 2018, "REGULAR", "2018-04-12",
                         [self.row("b", "2017-12-02", 0), {**row, "dd": 0}])
        self.assertEqual(tuple(self.db.execute("SELECT COUNT(*),SUM(dd) FROM player_games").fetchone()), (1,1))

    def test_cutoff_rejects_future(self):
        with self.assertRaises(ValueError):
            store_season(self.db, "1966", 2018, "REGULAR", "2017-12-01",
                         [self.row("a", "2017-12-02", 1)])

    def test_new_earlier_game_invalidates_old_coverage(self):
        row = self.row("a", "2017-12-02", 1)
        store_season(self.db, "1966", 2018, "REGULAR", "2017-12-03", [row], 1, "fixture")
        store_season(self.db, "1966", 2018, "REGULAR", "2017-12-04",
                     [row, self.row("b", "2017-12-01", 0)], 2, "fixture")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM season_coverage").fetchone()[0], 1)
