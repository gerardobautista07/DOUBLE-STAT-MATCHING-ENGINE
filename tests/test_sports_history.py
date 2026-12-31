import unittest
from datetime import date

from data.history_store import connect_history
from sports_probability.history_adapter import estimate_season
from sports_probability.features import season_features


class TestSportsHistory(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.args = dict(espn_player_id="1", season_end=2027,
                         season_type="REGULAR", target_date=date(2026, 12, 30))
        from data.sports_inputs import prepare
        prepare(self.db)
        for i in range(1, 21):
            day = f"2026-12-{i:02d}"
            self.db.execute(
                "INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                ("1", str(i), 2027, "REGULAR", day, day+"T20:00:00-05:00",
                 "2", "3" if i % 2 else "4",
                 "HOME" if i % 2 else "AWAY", int(i > 10), "ESPN_BOXSCORE"))
            self.db.execute("INSERT INTO sports_game_stats VALUES (?,?,?,?,?,?,?)",
                            ("1",str(i),10,10 if i>10 else 0,0,None,None))
        self.db.execute("INSERT INTO season_coverage VALUES (?,?,?,?,?,?,?,?)",
                        ("1", 2027, "REGULAR", "2026-12-29", 20, 20,
                         "synthetic fixture", "COUNT_RECONCILED"))

    def test_adapter(self):
        result = estimate_season(self.db, **self.args)
        self.assertEqual(result["probability"], 0.5)
        self.assertFalse(result["point_in_time_verified"])

    def test_missing_coverage(self):
        self.db.execute("DELETE FROM season_coverage")
        self.assertIsNone(estimate_season(self.db, **self.args)["probability"])

    def test_count_mismatch(self):
        self.db.execute("DELETE FROM sports_game_stats WHERE event_id='1'")
        self.db.execute("DELETE FROM player_games WHERE event_id='1'")
        self.assertIsNone(estimate_season(self.db, **self.args)["probability"])

    def test_late_correction(self):
        self.db.execute("INSERT INTO game_dd_reconciliation VALUES (?,?,?,?,?,?,?,?,?)",
                        ("1", "1", 100, "nba1", 0, 1, "NBA", "fixture",
                         "2026-12-30"))
        result = estimate_season(self.db, **self.args)
        self.assertTrue(result["late_review"])
        self.assertIsNone(result["probability"])

    def test_features(self):
        f = season_features(self.db, **self.args, opponent_id="3",
                            location="HOME")["features"]
        self.assertEqual(f["last_5"]["rate"], 1.0)
        self.assertEqual(f["last_10"]["dd"], 10)
        self.assertEqual(f["last_20"]["games"], 20)
        self.assertEqual(f["home"]["games"], 10)
        self.assertEqual(f["away"]["games"], 10)
        self.assertEqual(f["opponent"]["games"], 10)

    def test_unseen_opponent(self):
        f = season_features(self.db, **self.args, opponent_id="9",
                            location="AWAY")["features"]
        self.assertIsNone(f["opponent"]["rate"])

    def test_features_blocked_without_coverage(self):
        self.db.execute("DELETE FROM season_coverage")
        self.assertIsNone(season_features(self.db, **self.args,
                          opponent_id="3", location="HOME")["features"])

    def test_label_independence(self):
        self.db.execute("UPDATE player_games SET dd=1")
        self.assertEqual(estimate_season(self.db, **self.args)["dd"],10)
        self.db.execute("DELETE FROM sports_game_stats WHERE event_id='1'")
        self.assertIsNone(estimate_season(self.db, **self.args)["probability"])
