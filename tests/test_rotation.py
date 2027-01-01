import json
import sqlite3
import unittest
from datetime import date, datetime, timedelta

from data.rotation import projection, reader, workload
from data.prospective import EAST


class Rotation(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(
            """CREATE TABLE sports_dd(espn_player_id,event_id,game_date,team_id,season_end,season_type,
           minutes_seconds,starter,pts,reb,ast,label_source);
           CREATE TABLE dd_snapshot(snapshot,context);"""
        )
        self.now = datetime(2026, 12, 31, 19, tzinfo=EAST)
        self.game = dict(
            game_id="g",
            team_id="21",
            opponent_id="18",
            location="HOME",
            team_abbreviation="PHX",
            opponent_abbreviation="NYK",
            game_date="2026-12-31",
            scheduled_at="2027-01-01T02:00Z",
            season_end=2027,
            season_type="REGULAR",
        )
        self.player = dict(
            next_game=self.game,
            espn_team_id="21",
            team="PHX",
            identity_status="VERIFIED",
            espn_player_id="1",
            nba_player_id=31,
            full_name="Jane Doe",
            coverage="COUNT_RECONCILED",
        )
        self.row = dict(
            player=self.player,
            availability="Unknown",
            matchup=dict(cutoff="2026-12-30", inferred_role="starter"),
        )
        for i in range(21):
            self.db.execute(
                "INSERT INTO sports_dd VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    "1",
                    str(i),
                    f"2026-12-{11+i}",
                    "21" if i > 0 else "18",
                    2027,
                    "REGULAR",
                    60 * (10 + i),
                    int(i >= 10),
                    i,
                    1,
                    2,
                    "box",
                ),
            )
        self.data = dict(
            nba={},
            espn={},
            bulletin=dict(
                source="NBA",
                url="fixture",
                published=self.now.isoformat(),
                queried=self.now.isoformat(),
            ),
        )

    def lookup(self):
        return reader(self.db, "2026-12-31", self.data)(self.row, self.now)

    def test_cutoff_trade_change_joint_samples(self):
        x = self.lookup()
        self.assertTrue(x["role_change"])
        self.assertEqual(x["lineup"], "INFERRED")
        self.assertEqual(x["estimate"]["n"], 19)
        self.assertEqual(x["season"]["games"], 20)
        self.assertEqual(x["recent"]["5"]["mean"], 27)
        self.assertTrue(x["workload"]["back_to_back"])
        self.assertEqual(x["workload"]["4"]["minutes"], 110)
        self.assertEqual(x["workload"]["7"]["games"], 7)
        self.assertEqual(x["joint_samples"][-1]["pts"], 19)
        self.db.execute(
            "UPDATE sports_dd SET minutes_seconds=1,pts=500 WHERE event_id='20'"
        )
        self.assertEqual(x, self.lookup())
        self.now += timedelta(hours=2)
        self.assertEqual(self.lookup()["status"], "OUTSIDE_PREGAME")

    def test_missing_not_zero_and_partial(self):
        self.db.execute("UPDATE sports_dd SET minutes_seconds=NULL WHERE event_id='19'")
        x = self.lookup()
        self.assertIsNone(x["workload"]["7"]["minutes"])
        self.assertEqual(x["status"], "MISSING_MINUTES")
        self.player["coverage"] = "PARTIAL"
        self.assertIsNone(self.lookup()["workload"]["rest_days"])
        self.player["identity_status"] = "PENDING"
        self.assertIsNone(self.lookup()["estimate"])

    def test_absence_timing_identity_and_out(self):
        mate = dict(
            self.player, espn_player_id="2", nba_player_id=32, full_name="John Doe"
        )
        for p in (
            mate,
            self.player,
            dict(mate, espn_player_id="3", next_game=dict(self.game, game_id="other")),
        ):
            self.db.execute(
                "INSERT INTO dd_snapshot VALUES(?,?)", ("2026-12-31", json.dumps(p))
            )
        self.data["nba"][("2026-12-31", "NYK@PHX", "PHX", "johndoe")] = "Out"
        self.assertEqual([p["id"] for p in self.lookup()["teammates"]["out"]], ["2"])
        self.data["bulletin"]["published"] = (
            self.now + timedelta(minutes=5)
        ).isoformat()
        self.assertFalse(self.lookup()["teammates"]["out"])
        self.row["availability"] = "Out"
        x = self.lookup()
        self.assertEqual(x["status"], "OUT")
        self.assertFalse(x["joint_inputs_complete"])
        self.assertNotIn("minutes", x["estimate"])

    def test_gap_and_no_history(self):
        d = date(2027, 1, 1)
        prev = date(2026, 12, 30)
        rows = [dict(day=prev.isoformat(), minutes=20, starter=0)]
        self.assertIsNone(workload(rows, d, prev, {})["4"]["minutes"])
        self.assertIsNone(workload(rows, d, prev, {"2026-12-31": True})["rest_days"])
        self.assertEqual(workload(rows, d, prev, {"2026-12-31": False})["rest_days"], 1)
        self.assertIsNone(workload([], d, prev, {})["7"]["games"])

    def test_no_role_on_disagreement_or_short_window(self):
        self.row["matchup"]["inferred_role"] = "reserve"
        x = self.lookup()
        self.assertEqual(x["lineup"], "UNKNOWN")
        self.assertIsNone(x["confirmed_lineup"])
        self.db.execute("DELETE FROM sports_dd WHERE event_id != '19'")
        self.assertEqual(self.lookup()["status"], "SHORT_WINDOW")
        self.db.execute("INSERT INTO sports_dd SELECT * FROM sports_dd")
        self.assertEqual(self.lookup()["status"], "DUPLICATE_GAME")

    def test_empirical_weights(self):
        rows = [dict(minutes=n, starter=int(n < 20)) for n in [10, 12, 30, 35, 40]]
        est = projection(rows, "starter")
        self.assertEqual((est["p10"], est["minutes"], est["p90"]), (10, 30, 40))
        self.assertNotEqual(est["minutes"], sum(r["minutes"] for r in rows) / 5)
        self.assertEqual(projection(rows[:4], None)["reason"], "SHORT_WINDOW")
