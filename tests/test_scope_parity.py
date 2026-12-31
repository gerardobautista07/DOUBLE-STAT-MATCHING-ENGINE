import unittest
from data.history_store import connect_history, save_inventory, store_season
from engine.scenarios import evaluate_scope, project_query, direct_dd_matches


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.cutoff = "2026-12-29"
        save_inventory(
            self.db,
            "2026-12-30",
            [
                {
                    "espn_player_id": "a",
                    "full_name": "Example",
                    "identity_status": "ESPN_ONLY",
                }
            ],
        )
        self.context = {
            "game_date": "2026-12-30",
            "season_end": 2027,
            "season_type": "REGULAR",
            "team_id": "1",
            "opponent_id": "2",
            "location": "HOME",
        }
        row = dict(
            espn_player_id="a",
            event_id="1",
            season_end=2027,
            season_type="REGULAR",
            game_date="2026-12-23",
            game_timestamp="2026-12-23T19:00:00-05:00",
            team_id="1",
            opponent_id="2",
            location="HOME",
            dd=1,
            source="ESPN_BOXSCORE",
        )
        store_season(self.db, "a", 2027, "REGULAR", self.cutoff, [row], 1, "fixture")

    def evaluate(self, **filters):
        return evaluate_scope(
            self.db, "a", self.context, self.cutoff, [2027], ["REGULAR"], **filters
        )

    def test_three_outcomes(self):
        p = self.evaluate(location="HOME", opponent_id="2", weekday="Wednesday")[
            "projection"
        ]
        self.assertEqual(
            p["outcomes"],
            {
                "PLAYS_DD": {"games": 2, "dd": 2},
                "PLAYS_NO_DD": {"games": 2, "dd": 1},
                "DNP": {"games": 1, "dd": 1},
            },
        )

    def test_nonmatching_scope_no_increment(self):
        p = self.evaluate(location="AWAY")["projection"]
        self.assertFalse(p["applies"])
        self.assertTrue(all(v == {"games": 0, "dd": 0} for v in p["outcomes"].values()))
        self.assertEqual(direct_dd_matches(p, {"DD": "DOUBLE DOUBLE"}), [])

    def test_unknown_is_not_zero(self):
        r = evaluate_scope(
            self.db, "a", self.context, self.cutoff, [2026, 2027], ["REGULAR"]
        )
        self.assertEqual(r["status"], "PENDING_COVERAGE")
        self.assertIsNone(r["projection"])

    def test_future_or_stale_cutoff_rejected(self):
        for cut in ("2026-12-30", "2026-12-28"):
            with self.assertRaises(ValueError):
                evaluate_scope(self.db, "a", self.context, cut, [2027], ["REGULAR"])

    def test_direct_exact_match(self):
        # Isolated arithmetic fixture, not an actual career statistic.
        p = {"applies": True, "outcomes": {"PLAYS_DD": {"dd": 118}}}
        self.assertEqual(
            direct_dd_matches(p, {"DD": "DOUBLE DOUBLE"}),
            [
                {
                    "operation": "EXACT_EQUALITY",
                    "value": 118,
                    "expression_role": "DD",
                    "expression": "DOUBLE DOUBLE",
                    "cipher": "Ordinal",
                    "condition": "PLAYS_DD",
                }
            ],
        )

    def test_sunday_scenario(self):
        context = dict(self.context, game_date="2027-01-03")
        result = {
            "cutoff": "2027-01-02",
            "coverage_status": "COUNT_RECONCILED",
            "games": 665,
            "dd": 117,
            "scope": {
                "seasons": [2027],
                "season_types": ["REGULAR"],
                "team_id": None,
                "opponent_id": None,
                "location": None,
                "weekday": "Sunday",
                "month": None,
                "end_date": "2027-01-02",
                "start_date": None,
            },
            "last_dd_date": "2026-12-23",
            "last_game_date": "2026-12-23",
        }
        projection = project_query(result, context)
        self.assertTrue(projection["applies"])
        self.assertEqual(projection["outcomes"]["PLAYS_DD"], {"games": 666, "dd": 118})
        self.assertEqual(
            projection["outcomes"]["PLAYS_NO_DD"], {"games": 666, "dd": 117}
        )
        self.assertEqual(projection["outcomes"]["DNP"], {"games": 665, "dd": 117})
