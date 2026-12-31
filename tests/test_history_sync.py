import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from data.history_store import connect_history, save_inventory
from data.history_sync import SCHEMA, import_year, review
from data.history_queries import historical_input, HistoryCoverageError
from engine.scenarios import historical_dd


class TestBulk(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.db.executemany(
            "INSERT INTO dd_team VALUES (?,?)",
            [("1", "ATL"), ("2", "BOS"), ("3", "NOP")],
        )
        self.player = dict(
            nba_player_id=11,
            espn_player_id="44",
            full_name="Example Player",
            team="BOS",
            first_year=2027,
            birth_date="2000-01-01",
            identity_status="VERIFIED",
            next_game=dict(
                game_date="2026-12-31",
                season_end=2027,
                location="HOME",
                season_type="REGULAR",
                opponent_id="1",
            ),
        )
        self.day = date(2026, 12, 30)
        save_inventory(self.db, self.day.isoformat(), [self.player])
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "box.csv"
        self.header = (
            "game_id,season,season_type,game_date,athlete_id,team_abbreviation,"
            "opponent_team_abbreviation,home_away,did_not_play,points,rebounds,assists,steals,blocks,"
            "game_date_time,team_id,opponent_team_id,minutes\n"
        )
        self.one = "1,2027,2,2026-12-21,44,ATL,NO,away,false,10,10,0,0,0,2026-12-21T19:00-05:00,1,3,20\n"
        self.two = "2,2027,2,2026-12-24,44,BOS,ATL,home,false,10,9,0,0,0,2026-12-24T19:00-05:00,2,1,12\n"

    def load(self, lines):
        self.path.write_text(self.header + "".join(lines))
        with patch("data.history_sync.boxes", return_value=self.path) as fetch:
            for _ in range(2):
                import_year(self.db, {"44"}, 2027, self.day, 2027)
            fetch.assert_called_once()

    def check(self, expected):
        ref = {} if expected is None else {"2027-Regular Season": expected}
        review(
            self.db, dict(day=self.day.isoformat(), refs={"espn44": ref}), [self.player]
        )
        return historical_dd(self.db, "NBA:11", self.day.isoformat())

    def test_incremental_trade_cutoff_dnp(self):
        self.load(
            [
                self.one,
                self.two,
                self.one.replace("false", "true"),
                self.two.replace(",12\n", ",\n"),
                self.one.replace("12-21", "12-30"),
            ]
        )
        result = self.check(2)
        self.assertEqual(result["coverage"], "COUNT_RECONCILED")
        self.assertIsNone(result["debut_date"])
        stats = result["observed"]
        self.assertEqual(stats["total / carrera"]["games"], 2)
        self.assertEqual(stats["total / carrera"]["dd"], 1)
        self.assertEqual(stats["total / equipo"]["dd"], 0)
        self.assertEqual(stats["total / rival"]["next_dd"], 1)
        self.assertEqual(stats["total / AWAY"]["last_dd"], "2026-12-21")
        self.assertNotIn("next_dd", stats["total / AWAY"])
        self.assertIsNone(stats["Playoffs / carrera"])

    def test_duplicate(self):
        self.load([self.one, self.one])
        self.assertEqual(self.check(1)["coverage"], "DISCREPANCY")
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM player_games").fetchone()[0], 1
        )

    def test_partial_is_not_zero(self):
        self.load([self.one])
        self.assertEqual(self.check(None)["coverage"], "PARTIAL")
        result = self.check(2)
        self.assertIsNone(result["certified"])
        self.assertEqual(result["coverage"], "DISCREPANCY")
        with self.assertRaises(HistoryCoverageError):
            historical_input(self.db, "NBA:11", "2026-12-29")

    def test_negative_stat_missing_and_wrong_venue(self):
        self.load(
            [
                self.one.replace(",10,10,", ",-1,10,"),
                self.two.replace(",10,9,", ",,9,"),
                self.two.replace(",home,", ",neutral,"),
            ]
        )
        self.assertIsNone(self.check(None)["observed"])

    def test_steals_and_blocks(self):
        self.load([self.one.replace("10,10,0,0,0", "0,0,0,10,10")])
        self.assertEqual(self.check(1)["observed"]["total / carrera"]["dd"], 1)

    def test_certification_needs_every_nba_game(self):
        self.load([self.one, self.two])
        refs = {
            "espn44": {"2027-Regular Season": 2},
            "nba11": {"games": [["Dec 21, 2026", "ATL @ NOP", 1, "0020000001"]]},
        }

        def summary():
            review(self.db, dict(day=self.day.isoformat(), refs=refs), [self.player])
            return historical_dd(self.db, "NBA:11", self.day.isoformat(), evidence=True)

        count = summary()
        self.assertIsNone(count["certified"])
        self.assertNotIn("debut", count["evidence"]["dates"])
        self.assertEqual(len(count["evidence"]["gematria"]["REVELATION"]), 8)
        refs["nba11"]["games"].append(["Dec 24, 2026", "BOS vs. ATL", 0, "0020000002"])
        self.assertEqual(summary()["debut_date"], "2026-12-21")
        refs["nba11"]["games"][1][2] = 1
        self.assertEqual(summary()["coverage"], "DISCREPANCY")
        self.assertNotIn("next_dd", summary()["observed"]["total / carrera"])

    def test_reject_stale_coverage(self):
        self.load([self.one])
        self.check(1)
        self.db.execute("DELETE FROM season_coverage")
        with self.assertRaises(HistoryCoverageError):
            historical_input(self.db, "NBA:11", self.day.isoformat())
