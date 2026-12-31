"""Offline regression against the retained H.1 game-level evidence."""

import csv
import json
import unittest
from pathlib import Path
from data.h1 import queries, summary, complete_teams, PLAYERS, CUTOFF


class HistoryQueries(unittest.TestCase):
    def test_real_scopes(self):
        report = json.loads(Path("reports/H1.json").read_text())
        with open("reports/H1-games.csv") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 117)
        self.assertEqual(len({(r["nba_id"], r["nba_game"]) for r in rows}), 117)
        for r in rows:
            self.assertLessEqual(r["day"], CUTOFF)
            self.assertEqual((r["archive_match"], r["nba_box"]), ("True", "MATCH"))
            for key in ("year", "dd5", "dd3"):
                r[key] = int(r[key])
        for pid, name in PLAYERS.items():
            data = report["players"][name]
            self.assertEqual(data["matched"], data["appearances"])
            result = queries(pid, [r for r in rows if r["nba_id"] == pid], True)
            self.assertEqual(result, data["queries"])
        naz = report["players"]["Naz Reid"]["queries"]
        brook = report["players"]["Brook Lopez"]["queries"]
        for q, gp, dd in [
            (naz["season_regular"], 31, 11),
            (naz["career_thursday_REGULAR"], 46, 4),
            (naz["career_thursday_PLAYOFFS"], 7, 1),
            (naz["season_thursday_regular"], 2, 0),
            (brook["career_MIN_REGULAR"], 35, 5),
            (brook["career_MIN_PLAYOFFS"], 0, 0),
        ]:
            self.assertEqual((q["gp"], q["dd5"], q["dd3"]), (gp, dd, dd))
        self.assertEqual(naz["career_thursday_PLAYOFFS"]["dd5_dates"], ["2024-05-16"])
        self.assertEqual(
            brook["career_MIN_REGULAR"]["dd3_dates"],
            ["2008-12-05", "2009-10-28", "2011-04-05", "2015-12-20", "2026-12-02"],
        )

    def test_no_reference_and_distinct_definitions(self):
        self.assertIsNone(summary([], False)["gp"])
        result = summary([dict(day=CUTOFF, dd5=1, dd3=0)], True)
        self.assertEqual((result["dd5"], result["dd3"]), (1, 0))
        self.assertIsNone(summary([dict(day=CUTOFF, dd5=1, dd3=None)], False)["dd3"])

    def test_missing_team_ids_and_conflict(self):
        games = {"p": {"g": (CUTOFF, 0, 0, "AWAY", 1, 0)}}
        complete_teams(games, {(CUTOFF, 123, 456): "g"})
        self.assertEqual(games["p"]["g"][1:3], (456, 123))
        with self.assertRaises(ValueError):
            complete_teams(games, {(CUTOFF, 456, 123): "g"})
