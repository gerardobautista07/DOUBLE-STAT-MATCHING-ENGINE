"""Synthetic dates and outcomes. Never change the production ledger."""

from shutil import copyfile
import sqlite3
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from data.history_store import connect_history
from data.prospective import (
    EAST,
    TABLES,
    explicit_results,
    followup,
    register,
    sync_ledger,
)
from data.sports_inputs import prepare


class Rescheduling(unittest.TestCase):
    def setUp(self):
        self.db = self.database()
        clock = patch("data.prospective.datetime")
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.at(26)
        self.game = dict(
            game_id="g",
            game_date="2026-12-27",
            team_id="1",
            opponent_id="2",
            location="HOME",
            season_end=2027,
            season_type="REGULAR",
        )
        self.row = dict(
            player=dict(
                player_id="p",
                espn_player_id="a",
                cutoff="2026-12-25",
                next_game=self.game,
            ),
            grade="A",
            sports=dict(probability=0.95),
            availability="UNKNOWN",
        )
        self.assertTrue(register(self.db, self.row))

    def database(self):
        db = connect_history(":memory:")
        self.addCleanup(db.close)
        prepare(db)
        return db

    def at(self, day, hour=12):
        self.clock.now.return_value = datetime(2026, 12, day, hour, tzinfo=EAST)

    def move(self):
        self.at(28)
        self.game.update(
            game_date="2026-12-29",
            scheduled_at="2026-12-30T01:00:00Z",
            reason="snow",
            source="fixture",
        )
        self.confirm()
        self.row.update(grade="B", sports=dict(probability=0.9))
        self.assertFalse(register(self.db, self.row))

    def confirm(self):
        scheduled = self.summary("SCHEDULED", False)
        scheduled["header"]["competitions"][0]["reason"] = "snow"
        self.assertEqual(explicit_results(self.db, lambda url: scheduled), {})

    def summary(self, status="FINAL", start=True):
        game = dict(
            id="g",
            date="2026-12-30T01:00:00Z",
            status=dict(
                type=dict(name="STATUS_" + status, completed=status == "FINAL")
            ),
            competitors=[
                dict(homeAway=side, team=dict(id=team))
                for side, team in (("home", "1"), ("away", "2"))
            ],
        )
        if start:
            game["actualStartDate"] = "2026-12-30T00:00:00Z"
        teams = []
        for team, ids in (("1", "abc"), ("2", "x")):
            athletes = [
                dict(
                    athlete=dict(id=pid),
                    didNotPlay=pid == "b",
                    stats=["10", "11", "0", "1", "0"],
                )
                for pid in ids
            ]
            teams.append(
                dict(
                    team=dict(id=team),
                    statistics=[
                        dict(labels="PTS REB AST STL BLK".split(), athletes=athletes)
                    ],
                )
            )
        return dict(
            header=dict(id="g", season=dict(year=2027, type=2), competitions=[game]),
            boxscore=dict(players=teams),
        )

    def fetch(self, **kwargs):
        self.at(30)
        self.assertEqual(
            explicit_results(self.db, lambda url: self.summary(**kwargs)), {}
        )
        return followup(self.db)

    def test_latest_before_actual_start_and_roundtrip(self):
        for pid in "bc":
            self.row["player"]["espn_player_id"] = pid
            register(self.db, self.row)
        self.row["player"]["espn_player_id"] = "a"
        self.move()
        for hour, prob in [(18, 0.2), (19, 0.99)]:
            self.at(29, hour)
            self.row["sports"]["probability"] = prob
            register(self.db, self.row)
        result = self.fetch()
        self.assertEqual(
            (result["scored"], result["dnp"], result["unresolved"]), (0, 1, 0)
        )
        group = result["rescheduled"]
        self.assertEqual((group["scored"], group["missing_revision"]), (1, 1))
        self.assertAlmostEqual(group["brier"], 0.64)
        self.assertEqual(
            group["selected"],
            [dict(event="g", player="a", created="2026-12-29T18:00:00-05:00")],
        )
        self.assertEqual(
            tuple(
                self.db.execute(
                    "SELECT original_day,day,reason,source,detected FROM dd_schedule"
                ).fetchone()
            ),
            (
                "2026-12-27",
                "2026-12-29",
                "snow",
                "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=g",
                "2026-12-28T12:00:00-05:00",
            ),
        )
        for table in ("dd_schedule", "dd_starts"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(f"DELETE FROM {table}")
        with TemporaryDirectory() as folder:
            sync_ledger(self.db, folder, True)
            restored = self.database()
            self.assertEqual(sync_ledger(restored, folder), 0)
            self.assertEqual(followup(restored), result)
            for table in TABLES:
                query = f"SELECT * FROM {table} ORDER BY rowid"
                self.assertEqual(
                    self.db.execute(query).fetchall(),
                    restored.execute(query).fetchall(),
                )

    def test_abstention_does_not_fall_back(self):
        self.move()
        self.at(29)
        self.row["sports"]["probability"] = None
        register(self.db, self.row)
        group = self.fetch()["rescheduled"]
        self.assertEqual(len(group["selected"]), 1)
        self.assertEqual(group["scored"], 0)

    def test_sqlite_moved_result_then_independent_start(self):
        self.move()
        self.at(30)
        self.db.execute(
            """INSERT INTO player_games VALUES
            ('a','g',2027,'REGULAR','2026-12-29','2026-12-30T01:00:00Z','1','2','HOME',1,'ESPN_BOXSCORE')"""
        )
        self.db.execute("INSERT INTO sports_game_stats VALUES('a','g',10,11,0,1200,0)")
        result = followup(self.db)
        self.assertEqual((result["unresolved"], result["scored"]), (0, 0))
        self.assertEqual(self.fetch(start=False)["rescheduled"]["missing_start"], 1)
        self.assertEqual(self.fetch()["rescheduled"]["scored"], 1)

    def test_no_revision_if_discovered_at_settlement(self):
        result = self.fetch()
        self.assertEqual(result["scored"], 0)
        self.assertEqual(result["rescheduled"]["missing_revision"], 1)
        self.assertEqual(
            self.db.execute("SELECT day FROM dd_results").fetchone()[0], "2026-12-29"
        )

    def test_missing_then_postponed_then_confirmed_cancelled(self):
        self.at(28)
        self.assertIn("g", explicit_results(self.db, lambda url: {}))
        self.assertEqual(followup(self.db)["unresolved"], 1)
        self.assertEqual(self.fetch(status="POSTPONED")["postponed"], 1)
        self.assertEqual(self.fetch(status="POSTPONED")["unresolved"], 1)
        result = self.fetch(status="CANCELED")
        self.assertEqual(
            (result["unresolved"], result["cancelled"], result["dnp"]), (0, 1, 0)
        )
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM dd_schedule").fetchone()[0], 2
        )

    def test_old_batches_read_only(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        batch = Path("reports/ledger/20261231T131254108743.jsonl")
        copyfile(batch, folder / batch.name)
        restored = self.database()
        self.assertEqual(sync_ledger(restored, folder), 0)
        self.assertEqual(
            restored.execute("SELECT count(*) FROM frozen_dd").fetchone()[0], 460
        )
        self.assertEqual(
            restored.execute("SELECT count(*) FROM dd_revisions").fetchone()[0], 180
        )

    def test_move_back_to_original_date_requires_new_revision(self):
        self.confirm()
        self.game.update(game_date="2026-12-29")
        register(self.db, self.row)
        self.at(26, 15)
        self.game.update(game_date="2026-12-27")
        register(self.db, self.row)
        self.assertEqual(followup(self.db)["revisions"], 1)
        live = self.summary(status="SCHEDULED", start=False)
        live["header"]["competitions"][0]["date"] = "2026-12-27T19:00:00-05:00"
        self.assertEqual(explicit_results(self.db, lambda url: live), {})
        register(self.db, self.row)
        self.assertEqual(followup(self.db)["revisions"], 2)
        self.assertEqual(
            [
                tuple(r)
                for r in self.db.execute(
                    "SELECT previous_day,day FROM dd_schedule ORDER BY seq"
                )
            ],
            [("2026-12-27", "2026-12-29"), ("2026-12-29", "2026-12-27")],
        )
        self.at(30)
        result = self.summary()
        game = result["header"]["competitions"][0]
        game.update(
            date="2026-12-27T19:00:00-05:00",
            actualStartDate="2026-12-27T19:04:00-05:00",
        )
        self.assertEqual(explicit_results(self.db, lambda url: result), {})
        summary = followup(self.db)
        self.assertEqual(summary["scored"], 0)
        self.assertEqual(
            summary["rescheduled"]["selected"][0]["created"],
            "2026-12-26T15:00:00-05:00",
        )

    def test_malformed_start_does_not_block_result(self):
        self.move()
        self.at(30)
        box = self.summary()
        box["header"]["competitions"][0]["actualStartDate"] = "invalid"
        self.assertIn("g", explicit_results(self.db, lambda url: box))
        result = followup(self.db)
        self.assertEqual(result["unresolved"], 0)
        self.assertEqual(result["rescheduled"]["missing_start"], 1)
        self.assertEqual(self.fetch()["rescheduled"]["scored"], 1)

    def test_late_move_is_recorded_without_revision(self):
        self.at(29, 21)
        self.game.update(game_date="2026-12-29", scheduled_at="2026-12-30T01:00:00Z")
        self.assertFalse(register(self.db, self.row))
        summary = followup(self.db)
        self.assertEqual(summary["rescheduled"]["registered"], 0)
        self.assertEqual(summary["incidents"], 1)
        self.assertEqual(summary["revisions"], 0)

    def test_stale_snapshot_cannot_reopen_postponement(self):
        self.assertEqual(
            explicit_results(self.db, lambda url: self.summary("POSTPONED")), {}
        )
        self.row["sports"]["probability"] = 0.1
        self.assertFalse(register(self.db, self.row))
        pending = followup(self.db)
        self.assertEqual((pending["postponed"], pending["revisions"]), (1, 0))
        self.move()
        result = self.fetch()
        self.assertEqual((result["postponed"], result["rescheduled"]["scored"]), (0, 1))

    def test_late_joiner_original_after_move_and_restore(self):
        self.move()
        self.at(28, 14)
        self.row["player"]["espn_player_id"] = "c"
        self.assertTrue(register(self.db, self.row))
        with TemporaryDirectory() as folder:
            sync_ledger(self.db, folder, True)
            restored = self.database()
            sync_ledger(restored, folder)
            self.db = restored
            self.game.update(game_date="2026-12-27")
            self.assertFalse(register(restored, self.row))
            self.assertEqual(sync_ledger(restored, folder, True), 1)
            self.assertEqual(sync_ledger(restored, folder, True), 0)
            result = self.fetch()
            self.assertEqual(result["scored"], 0)
            group = result["rescheduled"]
            self.assertEqual(group["scored"], 2)
            self.assertEqual(
                group["selected"][-1],
                dict(event="g", player="c", created="2026-12-28T14:00:00-05:00"),
            )
            sync_ledger(restored, folder, True)
            clean = self.database()
            sync_ledger(clean, folder)
            self.assertEqual(followup(clean), result)

    def test_new_player_revision_supersedes_original(self):
        self.move()
        self.row["player"]["espn_player_id"] = "c"
        self.assertTrue(register(self.db, self.row))
        self.at(29, 18)
        self.row["sports"]["probability"] = 0.1
        register(self.db, self.row)
        group = self.fetch()["rescheduled"]
        self.assertEqual(group["scored"], 2)
        self.assertAlmostEqual(group["brier"], 0.41)

    def test_rejected_claim_is_idempotent_and_other_events_continue(self):
        original = tuple(self.db.execute("SELECT * FROM frozen_dd").fetchone())
        self.game.update(
            game_date="2026-12-29",
            source="ESPN scoreboard",
            scheduled_at="2026-12-30T01:00:00Z",
        )
        for _ in range(2):
            self.assertFalse(register(self.db, self.row))
        self.assertEqual(
            tuple(self.db.execute("SELECT * FROM frozen_dd").fetchone()), original
        )
        self.assertEqual(followup(self.db)["incidents"], 1)
        self.assertEqual(followup(self.db)["revisions"], 0)
        self.assertFalse(self.db.execute("SELECT * FROM dd_schedule").fetchall())
        self.game.update(game_id="unrelated")
        self.assertTrue(register(self.db, self.row))
        self.assertEqual(followup(self.db)["registered"], 2)

    def test_provider_wrong_season_or_venue_cannot_authorize_move(self):
        for field in ("season", "venue"):
            box = self.summary("SCHEDULED", False)
            if field == "season":
                box["header"]["season"]["year"] = 2026
            else:
                box["header"]["competitions"][0]["competitors"][0]["homeAway"] = "away"
            self.assertIn("g", explicit_results(self.db, lambda url: box))
        self.assertEqual(followup(self.db)["incidents"], 1)
        self.assertIsNone(self.db.execute("SELECT * FROM dd_schedule").fetchone())

    def test_requery_same_evidence_not_a_revision(self):
        evidence = dict(source="NBA", published="first", queried="one", raw="Out")
        self.row["availability_report"] = dict(status="Out", evidence=[evidence])
        self.row["availability"] = "Out"
        register(self.db, self.row)
        self.at(26, 13)
        evidence.update(queried="two", index_queried="two")
        register(self.db, self.row)
        self.assertEqual(followup(self.db)["revisions"], 1)
        evidence["published"] = "second"
        register(self.db, self.row)
        self.assertEqual(followup(self.db)["revisions"], 2)
