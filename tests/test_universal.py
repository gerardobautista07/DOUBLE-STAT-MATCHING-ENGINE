import unittest
from datetime import datetime
from unittest.mock import patch
from data.prospective import EAST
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
            self.assertEqual(
                summary["rotation"]["statuses"], {"NO_VERIFIED_FIXTURE": 2}
            )
            self.assertIsNone(a["rotation"]["estimate"])
            self.assertIsNone(b["rotation"]["workload"])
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

            # Generate twice through both real engines. Only the first fixture moves.
            db.execute("""UPDATE dd_snapshot SET context=json_set(context,
                '$.next_game.game_id','other') WHERE candidate_key='2'""")
            with patch("data.prospective.datetime") as clock, patch(
                "engine.universal.datetime", create=True
            ) as live:
                live.now.return_value = clock.now.return_value = datetime(
                    2026, 12, 30, 12, tzinfo=EAST
                )
                model = Release("models/2026-12-30")
                first = export(db, "2026-12-30", out, model, freeze=True)
                self.assertEqual(first["new_frozen"], 2)
                db.execute("""UPDATE dd_snapshot SET context=json_set(context,
                    '$.next_game.game_date','2027-01-02','$.next_game.arena','New arena')
                    WHERE candidate_key='1'""")
                rejected = export(db, "2026-12-30", out, model, freeze=True)
                self.assertEqual(rejected["prospective"]["incidents"], 1)
                self.assertEqual(rejected["prospective"]["revisions"], 0)
                self.assertEqual(rejected["roster"], 2)
                from data.prospective import explicit_results

                def scheduled(url):
                    event = url.split("=")[-1]
                    return {
                        "header": dict(
                            id=event,
                            season=dict(year=2027, type=2),
                            competitions=[
                                dict(
                                    id=event,
                                    date=(
                                        "2027-01-02" if event == "g" else "2026-12-31"
                                    )
                                    + "T20:00:00-05:00",
                                    status=dict(
                                        type=dict(
                                            name="STATUS_SCHEDULED", completed=False
                                        )
                                    ),
                                    competitors=[
                                        dict(homeAway="home", team=dict(id="1")),
                                        dict(homeAway="away", team=dict(id="2")),
                                    ],
                                )
                            ],
                        )
                    }

                self.assertEqual(explicit_results(db, scheduled), {})
                second = export(db, "2026-12-30", out, model, freeze=True)
                self.assertEqual((second["roster"], second["evaluated"]), (2, 1))
                self.assertEqual(second["prospective"]["rescheduled"]["registered"], 1)
                self.assertEqual(second["prospective"]["revisions"], 1)
                with gzip.open(Path(out) / "jugadores.jsonl.gz") as stream:
                    moved, other = map(json.loads, stream)
                revision = json.loads(
                    db.execute("SELECT payload FROM dd_revisions").fetchone()[0]
                )
                self.assertEqual(revision["arena"], "New arena")
                self.assertEqual(revision["sports"], moved["sports"])
                self.assertEqual(revision["grade"], moved["grade"])
                self.assertTrue(moved["sports"]["calibrated"])
                self.assertIsNone(other["sports"]["probability"])
                self.assertEqual(
                    len(other["analysis"]["catalog"]["double_double"]["ciphers"]), 8
                )

                db.execute("""UPDATE dd_snapshot SET context=json_set(context,
                    '$.next_game.game_date','2026-12-31') WHERE candidate_key='1'""")
                third = export(db, "2026-12-30", out, model, freeze=True)
                self.assertEqual(third["roster"], 2)
                self.assertEqual(third["prospective"]["revisions"], 1)
                self.assertEqual(
                    [r[0] for r in db.execute("SELECT day FROM dd_schedule")],
                    ["2027-01-02"],
                )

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
