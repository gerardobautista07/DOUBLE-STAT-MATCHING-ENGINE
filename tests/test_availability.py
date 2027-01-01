import json
import unittest
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from data.availability import (
    EAST,
    apply_report,
    normalize,
    resolve,
    parse_pdf,
    capture,
    espn_report,
    STATES,
)
from data.history_store import connect_history
from data.prospective import register, sync_ledger


class Availability(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 31, 19, tzinfo=EAST)
        self.tip = "2027-01-01T02:00Z"
        self.game = dict(
            game_id="g",
            team_id="21",
            opponent_id="18",
            team_abbreviation="PHX",
            game_date="2026-12-31",
            scheduled_at=self.tip,
            location="HOME",
            opponent_abbreviation="NY",
        )
        self.p = dict(
            identity_status="VERIFIED",
            nba_player_id=4,
            espn_player_id="2",
            espn_team_id="21",
            team="PHX",
            full_name="José Smith Jr.",
            next_game=self.game,
            cutoff="2026-12-30",
            player_id="NBA:4",
        )
        self.bulletin = dict(
            source="NBA",
            published=self.now.isoformat(),
            queried=self.now.isoformat(),
            url="fixture",
        )
        self.espn = dict(
            self.bulletin,
            source="ESPN",
            raw="Out",
            tip=self.tip,
            index_queried=self.now.isoformat(),
        )
        self.key = ("2026-12-31", "NYK@PHX", "PHX", "josesmith")
        self.data = dict(
            nba={}, espn={"g": {("21", "2"): [self.espn]}}, bulletin=self.bulletin
        )

    def status(self):
        return resolve(self.p, self.data, self.now)["status"]

    def test_official_publication_and_conflict(self):
        text = """Injury Report: 12/31/26 07:00 PM
12/31/2026   09:00 (ET)  NYK@PHX  New York Knicks    Smith, Jose  Out
                       Phoenix Suns   Smith Jr., José   Probable
                                      Brown, Bob    Available"""
        self.data["nba"] = parse_pdf(text, self.now)
        self.assertEqual(self.status(), "Probable")
        self.assertTrue(resolve(self.p, self.data, self.now)["conflict"])
        self.assertEqual(len(self.data["nba"]), 3)
        with self.assertRaises(ValueError):
            parse_pdf(text, self.now + timedelta(minutes=15))

    def test_statuses_and_no_inference(self):
        for value in STATES:
            self.assertEqual(normalize(value.upper()), value)
        self.assertEqual(self.status(), "Out")
        for raw in ("Day-To-Day", "GTD", None):
            self.espn["raw"] = raw
            self.assertEqual(self.status(), "Unknown")
        self.data["espn"] = {}
        self.assertEqual(self.status(), "Unknown")

    def test_bad_time_and_return(self):
        for override in [
            dict(published=None),
            dict(published="2026-12-31T20:00:00"),
            dict(published="2027-01-01T01:00Z"),
            dict(published="2026-12-20T12:00Z"),
            dict(tip="2027-01-01T01:00Z"),
            dict(return_date="2026-12-31"),
        ]:
            self.data["espn"]["g"][("21", "2")] = [self.espn | override]
            self.assertEqual(self.status(), "Unknown")
        self.assertEqual(
            resolve(self.p, self.data, self.now + timedelta(hours=2))["status"],
            "Unknown",
        )

    def test_identification_and_game(self):
        for override in [
            dict(espn_player_id="3"),
            dict(espn_team_id="18"),
            dict(identity_status="ESPN_ONLY"),
            dict(next_game=self.game | dict(game_id="x")),
        ]:
            self.assertEqual(
                resolve(self.p | override, self.data, self.now)["status"], "Unknown"
            )

    @patch("data.availability.requests.get")
    def test_wrong_summary(self, get):
        get.return_value.json.return_value = {
            "header": {"id": "other", "competitions": [{"competitors": []}]}
        }
        with self.assertRaises(ValueError):
            espn_report(self.game)

    @patch("data.availability.espn_report", side_effect=TimeoutError)
    @patch("data.availability.nba_report", side_effect=OSError)
    @patch("data.availability.injury_index", side_effect=TimeoutError)
    def test_outage(self, *args):
        game = self.game | dict(
            scheduled_at=(datetime.now(EAST) + timedelta(hours=2)).isoformat()
        )
        data = capture([game])
        self.assertEqual(set(data["errors"]), {"g", "NBA", "ESPN"})
        self.assertEqual(resolve(self.p, data, self.now)["status"], "Unknown")

    @patch("data.prospective.datetime")
    def test_revision_restored_without_changing_sports_or_original(self, clock):
        db = connect_history(":memory:")
        clean = connect_history(":memory:")
        self.addCleanup(db.close)
        self.addCleanup(clean.close)
        row = dict(
            player=self.p,
            sports=dict(probability=0.42, participation_probability=None),
            grade="A",
            warnings=["UNKNOWN"],
        )
        with TemporaryDirectory() as folder:
            for i, status in enumerate(["Out", "Available"]):
                clock.now.return_value = self.now + timedelta(minutes=i)
                self.espn.update(
                    raw=status,
                    queried=clock.now.return_value.isoformat(),
                    published=clock.now.return_value.isoformat(),
                )
                self.espn["index_queried"] = self.espn["queried"]
                apply_report(row, self.data, clock.now.return_value)
                register(db, row)
                sync_ledger(db, folder, True)
            self.assertEqual(sync_ledger(clean, folder), 0)
            for table, status in [("frozen_dd", "Out"), ("dd_revisions", "Available")]:
                value = json.loads(
                    clean.execute(f"SELECT payload FROM {table}").fetchone()[0]
                )
                self.assertEqual(value["availability"], status)
                self.assertEqual(value["availability_report"]["source"], "ESPN")
                self.assertEqual(value["sports"], row["sports"])
                self.assertEqual(value["grade"], "A")

    def test_previous_game_cannot_supply_out_status(self):
        from data.availability import mentions_fixture

        rival = dict(name="Suns", location="Phoenix")
        self.assertFalse(
            mentions_fixture("Out Wednesday against the Suns", self.tip, rival)
        )
        self.assertFalse(
            mentions_fixture("Out Thursday against the Hornets", self.tip, rival)
        )
        self.assertTrue(
            mentions_fixture("Out for Thursday's game at Phoenix", self.tip, rival)
        )
