import unittest

from data.history_store import connect_history, save_inventory, store_season
from data.history_queries import query_dd, HistoryCoverageError


class HistoryQueryTests(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.cutoff = "2018-06-30"
        save_inventory(self.db, "2026-12-29", [{
            "nba_player_id": 2544, "espn_player_id": "1966", "full_name": "LeBron",
            "identity_status": "NAME_MATCH_PENDING_VERIFICATION",
        }])
        def row(event, day, dd, opponent, location, competition="REGULAR"):
            return {"espn_player_id": "1966", "event_id": event, "season_end": 2018,
                    "season_type": competition, "game_date": day,
                    "game_timestamp": day+"T20:00:00-05:00", "team_id": "5",
                    "opponent_id": opponent, "location": location, "dd": dd,
                    "source": "ESPN_BOXSCORE"}
        regular = [row("a", "2017-12-05", 1, "2", "AWAY"),
                   row("b", "2017-12-12", 0, "2", "AWAY"),
                   row("c", "2017-12-13", 1, "2", "HOME"),
                   row("d", "2018-01-02", 1, "3", "AWAY")]
        playoffs = [row("p", "2018-05-01", 1, "2", "AWAY", "PLAYOFFS")]
        store_season(self.db, "1966", 2018, "REGULAR", self.cutoff, regular, 4, "fixture")
        store_season(self.db, "1966", 2018, "PLAYOFFS", self.cutoff, playoffs, 1, "fixture")

    def tearDown(self):
        self.db.close()

    def query(self, **kwargs):
        return query_dd(self.db, "1966", [2018], ["REGULAR"], self.cutoff, **kwargs)

    def test_filters_are_intersection(self):
        result = self.query(team_id="5", opponent_id="2", location="AWAY",
                            weekday="Tuesday", month=12)
        self.assertEqual((result["games"], result["dd"], result["without_dd"]), (2,1,1))
        self.assertEqual(result["last_dd_date"], "2017-12-05")
        self.assertEqual(result["last_game_date"], "2017-12-12")
        self.assertEqual(result["next_dd_if_matching_context"], 2)

    def test_explicit_combined(self):
        result = query_dd(self.db, "1966", [2018], ["REGULAR","PLAYOFFS"], self.cutoff)
        self.assertEqual((result["games"], result["dd"]), (5,4))

    def test_zero_not_missing(self):
        result = self.query(opponent_id="99")
        self.assertEqual((result["games"], result["dd"]), (0,0))
        self.assertIsNone(result["last_dd_date"])

    def test_missing_season_not_zero(self):
        with self.assertRaises(HistoryCoverageError):
            query_dd(self.db, "1966", [2018,2019], ["REGULAR"], self.cutoff)

    def test_future_cutoff_rejected(self):
        with self.assertRaises(ValueError):
            self.query(end_date="2018-07-01")

    def test_partial_coverage_rejected(self):
        self.db.execute("UPDATE season_coverage SET status='PARTIAL' WHERE season_type='REGULAR'")
        with self.assertRaises(HistoryCoverageError):
            self.query()

    def test_dates_and_no_lookahead(self):
        result = self.query(end_date="2017-12-05")
        self.assertEqual((result["games"], result["dd"]), (1,1))

    def test_corrupt_count_rejected(self):
        self.db.execute("DELETE FROM player_games WHERE event_id='a'")
        with self.assertRaises(HistoryCoverageError):
            self.query()
