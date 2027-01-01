import csv
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from data.matchup import reader, role, columns, group


class Matchup(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute(
            "CREATE TABLE effective_player_games(game_date,event_id,team_id,opponent_id,location,season_end,season_type)"
        )
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "live").mkdir()
        self.path = self.root / "live/2027.csv"
        self.rows = []
        for i in range(1, 24):
            day = f"2026-11-{i:02}"
            gid = str(i)
            self.db.execute(
                "INSERT INTO effective_player_games VALUES (?,?,?,?,?,?,?)",
                (day, gid, "1", "2", "HOME" if i % 2 else "AWAY", 2027, "REGULAR"),
            )
            for t in (1, 2):
                for j in range(5):
                    self.rows.append(
                        dict(
                            game_date=day,
                            game_id=gid,
                            season=2027,
                            season_type=2,
                            team_id=t,
                            opponent_team_id=3 - t,
                            home_away="home" if i % 2 == t % 2 else "away",
                            athlete_id=f"{t}{j}",
                            starter="true" if i < 12 else "false",
                            did_not_play="false",
                            points=20 if t == 1 else 19,
                            team_score=100 if t == 1 else 95,
                            opponent_team_score=95 if t == 1 else 100,
                            rebounds=i if j == 0 else 2,
                            assists=10 if j == 0 else 0,
                            athlete_position_abbreviation="G" if j == 0 else "C",
                            minutes=48,
                            field_goals_attempted=20,
                            free_throws_attempted=0,
                            offensive_rebounds=1,
                            turnovers=1,
                        )
                    )
        self.p = dict(
            cutoff="2026-11-23",
            identity_status="VERIFIED",
            espn_player_id="10",
            espn_team_id="1",
            roster_position="PG",
            next_game=dict(
                game_id="23",
                game_date="2026-11-23",
                season_end=2027,
                season_type="REGULAR",
                team_id="1",
                opponent_id="2",
                location="HOME",
            ),
        )

    def lookup(self):
        with self.path.open("w") as f:
            writer = csv.DictWriter(f, fieldnames=self.rows[0])
            writer.writeheader()
            writer.writerows(self.rows)
        return reader(self.db, "2026-11-23", self.root)(self.p)

    def test_prior_only_venue_role_and_position(self):
        self.rows.append(dict(self.rows[0], athlete_id="DNP", did_not_play="true"))
        x = self.lookup()
        self.assertEqual(x["position_group"], "G")
        self.assertEqual(x["inferred_role"], "reserve")
        self.assertEqual([w["events"] for w in x["windows"].values()], [5, 10, 20, 22])
        w = x["windows"]["5"]
        self.assertEqual(w["last"], "2026-11-22")
        self.assertEqual(w["overall"]["dd"], 5)
        self.assertEqual(w["position"]["appearances"], 5)
        self.assertEqual(w["position"]["per_appearance"]["reb"], 20)
        self.assertEqual(w["same_location"]["games"], 2)
        self.assertEqual(w["estimated_pts_per100"], 100)
        self.assertEqual(x["windows"]["season"]["role"]["games"], 5)
        self.assertEqual(columns(x)["overall_ast_per_game_10"], 10)
        self.assertEqual(columns(x).keys(), columns(None).keys())

    def test_missing_and_duplicate_never_backfill(self):
        self.rows.append(self.rows[-11])
        self.rows[-22]["turnovers"] = ""
        x = self.lookup()
        self.assertEqual(x["missing"], ["22"])
        self.assertEqual(x["windows"]["5"]["overall"]["games"], 4)
        self.assertEqual(x["windows"]["5"]["efficiency_games"], 3)
        self.p["next_game"]["season_type"] = "PLAYOFFS"
        self.assertIsNone(self.lookup()["windows"]["season"]["overall"])

    def test_unverified_and_source_outage(self):
        self.p["identity_status"] = "ESPN_ONLY"
        x = self.lookup()
        self.assertIsNone(x["inferred_role"])
        self.assertIsNone(x["roster_position"])
        self.path.unlink()
        ctx = reader(self.db, "2026-11-23", self.root)(self.p)
        self.assertEqual(ctx["source_error"], "FileNotFoundError")
        self.assertIsNone(columns(ctx)["overall_dd_5"])
        self.p["next_game"]["game_id"] = "21"
        self.assertIsNone(self.lookup())

    def test_cold_restore(self):
        from data.matchup import preserve
        from unittest.mock import patch

        original = self.lookup()
        with patch("data.matchup.boxes", return_value=self.path) as download:
            sha = preserve(self.db, 2027, "2026-11-22", self.root / "empty")
            self.assertTrue(sha)
            self.path.unlink()
            self.assertEqual(preserve(self.db, 2027, "2026-11-22", self.root), sha)
            download.assert_called_once_with(2027, True)
        recovered = reader(self.db, "2026-11-23", self.root)(self.p)
        self.assertEqual(recovered["source_sha256"], sha)
        self.assertEqual(original["windows"], recovered["windows"])

    def test_separation(self):
        self.assertEqual(len({group(k) for k in ("Out", "Available", "Unknown")}), 3)
        self.assertIsNone(role([1] * 5 + [0] * 5))
        self.assertIsNone(role([1] * 9 + [None]))
