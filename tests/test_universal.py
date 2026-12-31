import unittest
import json
import gzip
from tempfile import TemporaryDirectory
from pathlib import Path
from data.history_store import connect_history
from data.history_sync import SCHEMA
from data.sports_inputs import prepare
from engine.universal import export
from sports_probability.release import Release


class Universal(unittest.TestCase):
    def test_roster_export(self):
        db = connect_history(":memory:")
        self.addCleanup(db.close)
        db.executescript(SCHEMA)
        prepare(db)
        db.executemany("INSERT INTO dd_team VALUES (?,?)", [("1", "BOS"), ("2", "CLE")])
        game = dict(
            game_id="g",
            game_date="2026-12-31",
            season_end=2027,
            season_type="REGULAR",
            location="HOME",
            team_id="1",
            opponent_id="2",
            arena="Test",
        )
        for key, status in (("1", "CERTIFIED"), ("2", "PENDING")):
            p = dict(
                full_name="Player Test",
                team="BOS",
                espn_player_id=key,
                identity_status="VERIFIED",
                birth_date=None,
                next_game=game,
            )
            db.execute(
                "INSERT INTO dd_snapshot VALUES(?,?,?,?,?,?,?)",
                ("2026-12-30", "2026-12-29", key, json.dumps(p), status, None, "{}"),
            )
        for i in range(1, 21):
            day = f"2026-12-{i:02}"
            db.execute(
                "INSERT INTO player_games VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    "1",
                    str(i),
                    2027,
                    "REGULAR",
                    day,
                    day + "T20:00:00-05:00",
                    "1",
                    "2",
                    "HOME",
                    1,
                    "ESPN_BOXSCORE",
                ),
            )
            db.execute(
                "INSERT INTO sports_game_stats VALUES(?,?,?,?,?,?,?)",
                ("1", str(i), 10, 10, 1, None, None),
            )
        db.execute(
            "INSERT INTO season_coverage VALUES('1',2027,'REGULAR','2026-12-29',20,20,'fixture','COUNT_RECONCILED')"
        )
        with TemporaryDirectory() as out:
            summary = export(db, "2026-12-30", out, Release("models/2026-12-30"))
            self.assertEqual((summary["roster"], summary["evaluated"]), (2, 1))
            with gzip.open(Path(out) / "jugadores.jsonl.gz") as stream:
                a, b = map(json.loads, stream)
            self.assertTrue(a["sports"]["calibrated"])
            self.assertEqual(
                a["player"]["sports_observed"]["total / carrera"]["dd"], 20
            )
            self.assertEqual(a["sports_scenarios"][0]["scope"]["source"], "sports_dd")
            self.assertIsNone(b["player"]["sports_observed"])
            self.assertIn("PLAYS_NO_DD", a["scenarios"][0]["outcomes"])
            self.assertEqual(
                len(b["analysis"]["catalog"]["double_double"]["ciphers"]), 8
            )
            self.assertIsNone(b["sports"]["probability"])

    def test_inventory_without_snapshot(self):
        from data.history_store import save_inventory
        from engine.daily_scan import scan_sqlite
        from engine.integrated import daily

        db = connect_history(":memory:")
        self.addCleanup(db.close)
        db.executescript(SCHEMA)
        snapshot = "2026-12-30"
        save_inventory(
            db,
            snapshot,
            [
                dict(
                    full_name="Unknown Player",
                    nba_player_id=7,
                    identity_status="NBA_ONLY",
                )
            ],
        )
        (row,) = daily(db, snapshot)
        self.assertIn("MISSING_SNAPSHOT", row["warnings"])
        self.assertIsNone(row["sports"]["probability"])
        self.assertIsNone(row["player"]["observed"])
        self.assertEqual(scan_sqlite(db, snapshot)["reported_count"], 1)
