import unittest
from datetime import date
from importlib.util import find_spec


@unittest.skipUnless(
    all(find_spec(x) for x in ("sklearn", "lightgbm", "xgboost")), "requirements-sports"
)
class Calibration(unittest.TestCase):
    def test_intervals(self):
        from sports_probability.calibration import metrics, reliability_svg

        m = metrics([0, 1, 1, 0], [0.7, 0.8, 0.9, 1])
        self.assertEqual([b["n"] for b in m["bins"][-3:]], [1, 1, 2])
        self.assertEqual(reliability_svg(m).count("<circle"), 3)
        self.assertIsNone(m["bins"][0]["observed"])
        with self.assertRaises(ValueError):
            metrics([0, 1], [0.5, 1.1])

    def test_models(self):
        from sports_probability.calibrated_pilot import run

        dates = [date(2025, 1, 1), date(2025, 9, 1), date(2026, 2, 1), date(2026, 9, 1)]
        rows = [(d, [i % 5, i % 7], int(i % 3 == 0)) for d in dates for i in range(105)]
        with self.assertRaises(ValueError):
            run(rows[:-105])
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json

        with TemporaryDirectory() as folder:
            path = Path(folder) / "v1"
            r = run(rows, artifact_dir=path)
            self.assertEqual(len(list(path.glob("*.svg"))), 12)
            manifest = json.loads((path / "manifest.json").read_text())
            self.assertEqual(manifest["winner"], r["winner"])
            self.assertEqual(len(manifest["calibrators"]["ensemble"]["beta"]), 3)
        self.assertEqual(len(r["results"]), 12)
        changed = run([(d, x, 1 - y if d == dates[-1] else y) for d, x, y in rows])
        self.assertEqual(r["winner"], changed["winner"])
        for key, v in r["results"].items():
            self.assertEqual(v["selection"], changed["results"][key]["selection"])

    def test_shared_cutoff_and_gap(self):
        from data.history_store import connect_history
        from data.sports_inputs import prepare
        from sports_probability.bulk_model_pilot import shared_dataset

        db = connect_history(":memory:")
        self.addCleanup(db.close)
        prepare(db)
        db.execute("CREATE TABLE dd_snapshot(snapshot,cutoff,status,context)")
        db.execute("""INSERT INTO dd_snapshot VALUES('2026-12-30','2026-12-21',
                   'CERTIFIED','{"espn_player_id":"1"}')""")
        for i in range(1, 24):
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
                    "2",
                    "3",
                    "HOME",
                    1,
                    "ESPN_BOXSCORE",
                ),
            )
            db.execute(
                "INSERT INTO sports_game_stats VALUES(?,?,?,?,?,?,?)",
                ("1", str(i), 11, 11, 11, None, None),
            )
        examples = shared_dataset(db, "2026-12-30")
        self.assertEqual([r[0].day for r in examples], [21])
        db.execute("DELETE FROM sports_game_stats WHERE event_id='19'")
        self.assertEqual(shared_dataset(db, "2026-12-30"), [])

    def test_release_alignment(self):
        from sports_probability.release import Release
        from sports_probability.bulk_model_pilot import rolling_examples
        from unittest.mock import Mock
        import numpy as np

        m = Release.__new__(Release)
        m.meta = {"snapshot": "2026-12-21"}
        m.winner = "xgboost_sigmoid"
        m.predict = Mock(return_value=[0.31])
        games = [
            (date(2026, 12, i), "p", str(i), [10, 11, 1], 1, 1, 0) for i in range(1, 22)
        ]
        rows = [(e, str(d), *v, y, "test") for d, p, e, v, y, h, a in games[:-1]]
        target = dict(location="HOME", season_type="REGULAR")
        self.assertEqual(m(rows, target, date(2026, 12, 20))["probability"], 0.31)
        np.testing.assert_allclose(
            m.predict.call_args.args[0][0], rolling_examples(games)[0][1]
        )
        with self.assertRaises(ValueError):
            m(rows, target, date(2026, 12, 19))
