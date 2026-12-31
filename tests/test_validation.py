import unittest
from datetime import datetime
from unittest.mock import patch
from data.prospective import register, followup, EAST
from data.history_store import connect_history
from data.sports_inputs import prepare
from engine.validation import evaluate


class Validation(unittest.TestCase):
    def test_control(self):
        rows = [
            dict(
                player=str(i),
                event=day,
                day=day,
                dd=i % 2,
                baseline=0.3,
                grade="A",
                primary=True,
                direct=False,
                bridges=True,
            )
            for day in ("2026-11-01", "2026-12-01")
            for i in range(10)
        ]
        result = evaluate(rows, iterations=9)
        self.assertEqual(result["negative"]["n"], 10)
        self.assertEqual(result["controls"]["A"]["p_bonferroni"], 1)
        with self.assertRaises(ValueError):
            evaluate(rows + rows[:1])

    @patch("data.prospective.datetime")
    def test_freeze(self, clock):
        db = connect_history(":memory:")
        self.addCleanup(db.close)
        prepare(db)
        clock.now.return_value = datetime(2026, 12, 30, tzinfo=EAST)
        row = dict(
            player=dict(
                player_id="p",
                espn_player_id="1",
                cutoff="2026-12-29",
                next_game=dict(
                    game_id="e", game_date="2026-12-31", team_id="2", opponent_id="3"
                ),
            ),
            sports={"probability": 0.2},
            grade=None,
            availability="UNKNOWN",
        )
        self.assertTrue(register(db, row))
        row["sports"]["probability"] = 0.9
        self.assertFalse(register(db, row))
        self.assertEqual(followup(db)["unresolved"], 1)
        clock.now.return_value = datetime(2027, 1, 1, tzinfo=EAST)
        db.execute(
            "INSERT INTO player_games VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                "1",
                "e",
                2027,
                "REGULAR",
                "2026-12-31",
                "2026-12-31T20:00:00-05:00",
                "2",
                "3",
                "HOME",
                0,
                "ESPN_BOXSCORE",
            ),
        )
        db.execute("INSERT INTO sports_game_stats VALUES('1','e',1,2,3,10,0)")
        self.assertEqual(followup(db)["scored"], 1)
        row["player"]["next_game"]["game_id"] = "other"
        self.assertFalse(register(db, row))

    def test_restored_ledger(self):
        from data.prospective import restore

        db = connect_history(":memory:")
        self.addCleanup(db.close)
        prepare(db)
        for _ in range(2):
            with open("reports/frozen-2026-12-31.jsonl") as f:
                restore(db, f)
        self.assertEqual(followup(db)["registered"], 180)

    @patch("data.prospective.datetime")
    def test_same_day_revisions_and_permanent_result(self, clock):
        import sqlite3

        db = connect_history(":memory:")
        self.addCleanup(db.close)
        prepare(db)
        clock.now.return_value = datetime(2026, 12, 30, 17, tzinfo=EAST)
        game = dict(game_id="g", game_date="2026-12-30", team_id="2", opponent_id="3")
        row = dict(
            player=dict(
                player_id="p", espn_player_id="1", cutoff="2026-12-29", next_game=game
            ),
            sports={"probability": 0.5},
            grade=None,
            availability="UNKNOWN",
        )
        self.assertFalse(register(db, row))
        game["scheduled_at"] = "2026-12-31T00:00:00Z"
        self.assertTrue(register(db, row))
        row["sports"]["probability"] = 0.7
        self.assertFalse(register(db, row))
        clock.now.return_value = datetime(2026, 12, 30, 19, tzinfo=EAST)
        row["sports"]["probability"] = 0.8
        self.assertFalse(register(db, row))
        self.assertEqual(followup(db)["revisions"], 1)
        clock.now.return_value = datetime(2026, 12, 31, tzinfo=EAST)
        db.execute(
            "INSERT INTO player_games VALUES('1','g',2027,'REGULAR','2026-12-30','2026-12-30T19:00:00-05:00','2','3','HOME',1,'ESPN_BOXSCORE')"
        )
        db.execute("INSERT INTO sports_game_stats VALUES('1','g',10,2,1,60,0)")
        self.assertEqual(followup(db)["scored"], 1)
        db.execute("UPDATE sports_game_stats SET reb=10")
        followup(db)
        self.assertEqual(
            tuple(
                db.execute("SELECT historical_dd,sports_dd FROM dd_results").fetchone()
            ),
            (1, 0),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute(
                "INSERT OR REPLACE INTO frozen_dd SELECT player,event,day,created,'{}' FROM frozen_dd"
            )
        for table in ("frozen_dd", "dd_revisions", "dd_results"):
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(f"DELETE FROM {table}")

    def test_permanent_roundtrip(self):
        from tempfile import TemporaryDirectory
        from data.prospective import restore, sync_ledger

        with TemporaryDirectory() as folder:
            db = connect_history(":memory:")
            self.addCleanup(db.close)
            with open("reports/frozen-2026-12-31.jsonl") as f:
                restore(db, f)
            self.assertEqual(sync_ledger(db, folder, True), 180)
            self.assertEqual(sync_ledger(db, folder, True), 0)
            clean = connect_history(":memory:")
            self.addCleanup(clean.close)
            self.assertEqual(sync_ledger(clean, folder), 0)
            self.assertEqual(followup(clean)["registered"], 180)
