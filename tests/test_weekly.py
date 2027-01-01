"""Only synthetic boundary cases. The production ledger is never opened."""

import json
import math
import sqlite3
import unittest

from data.prospective import schema
from data.weekly import MODEL, stats, decision, evaluate, pair, read_starts

DAY = "2027-01-03"
TIP = "2027-01-03T20:00:00-05:00"
START = "2027-01-03T19:00:00-05:00"


def payload(p=0.2):
    return dict(
        season=2027,
        competition="REGULAR",
        cutoff="2027-01-01",
        team="1",
        opponent="2",
        tip=TIP,
        grade="A",
        sports=dict(
            probability=p,
            conditional_on_playing=True,
            games=28,
            dd=2,
            baseline_probability=0.1,
            status="RETROSPECTIVE_MODEL",
            model_version=MODEL,
        ),
    )


class Weekly(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        schema(self.db)

    def add(
        self,
        pid="1",
        p=0.2,
        status="PLAYED",
        recorded="2027-01-04T09:00:00Z",
        data=None,
        day=DAY,
    ):
        data = payload(p) if data is None else data
        self.db.execute(
            "insert into frozen_dd values(?,?,?,?,?)",
            (pid, "g", day, day + "T11:00:00-05:00", json.dumps(data)),
        )
        if status:
            self.db.execute(
                "insert into dd_results values(?,?,?,?,?,?,?,?)",
                (
                    pid,
                    "g",
                    DAY,
                    recorded,
                    status,
                    1 if status == "PLAYED" else None,
                    0 if status == "PLAYED" else None,
                    "fixture",
                ),
            )

    def start(self):
        self.db.execute(
            "insert into dd_starts values(?,?,?,?,?)", ("g", DAY, START, "fixture", TIP)
        )

    def revision(self, hour, p):
        self.db.execute(
            "insert into dd_revisions values(?,?,?,?,?)",
            ("1", "g", DAY, DAY + "T" + hour + ":00-05:00", json.dumps(payload(p))),
        )

    def result(self):
        return evaluate(self.db, "2027-01-04")

    def test_dd_label_original_and_latest_strictly_before_start(self):
        self.add()
        self.start()
        self.revision("17:00", 0.1)
        self.revision("18:00", 0.8)
        self.revision("19:00", 0.99)
        self.revision("19:10", 0.01)
        report = self.result()
        x = report["groups"]["prospective"]
        self.assertEqual(x["primary"]["dd"], 0)
        self.assertAlmostEqual(x["primary"]["model"]["brier"], 0.04)
        self.assertAlmostEqual(x["secondary"]["model"]["brier"], 0.64)
        self.assertEqual(x["primary"]["n"], 1)
        self.assertEqual(report["decision"], "INCONCLUSA")
        self.assertIsNone(x["primary"]["by_day"])
        self.assertEqual(x["primary"], report["groups"]["week_prospective"]["primary"])

    def test_missing_start_abstention_and_history(self):
        self.add()
        self.assertEqual(self.result()["groups"]["prospective"]["primary"]["n"], 0)
        self.start()
        self.revision("18:00", None)
        self.add("2", None)
        self.add("3", status="DNP")
        self.add("4", status=None)
        for field in ("games", "dd", "baseline_probability"):
            data = payload()
            del data["sports"][field]
            self.add(field, data=data)
        x = self.result()["groups"]["prospective"]
        self.assertEqual(x["primary"]["n"], 1)
        self.assertEqual(x["secondary"]["n"], 0)
        self.assertEqual(x["counts"]["dnp"], 1)
        self.assertEqual(x["counts"]["pending"], 1)
        self.assertEqual(x["counts"]["primary_abstention"], 1)
        self.assertEqual(x["counts"]["primary_missing_history"], 2)
        self.assertEqual(x["counts"]["primary_history_conflict"], 1)

    def test_known_results_and_postseason_excluded(self):
        self.add(recorded="2027-01-01T01:49:21+00:00")
        self.add("2", data=dict(payload(), competition="PLAYOFFS"))
        self.add("3", data=dict(payload(), competition=None))
        self.start()
        r = self.result()
        self.assertEqual(r["groups"]["historical"]["primary"]["n"], 1)
        self.assertEqual(r["groups"]["prospective"]["primary"]["n"], 0)
        self.assertEqual(
            r["excluded"], dict(other_competition=1, legacy_without_phase=1)
        )

    def test_reprogrammed_separate(self):
        self.add(day="2027-01-02")
        self.start()
        self.db.execute(
            "insert into dd_schedule values('g',1,'2027-01-02','2027-01-02',?,'RESCHEDULED',null,'test',?)",
            (DAY, DAY + "T15:00:00-05:00"),
        )
        self.revision("14:00", 0.9)
        self.assertEqual(self.result()["groups"]["prospective"]["rescheduled"]["n"], 0)
        self.revision("18:00", 0.4)
        r = self.result()["groups"]["prospective"]
        self.assertEqual(
            [r[k]["n"] for k in ("primary", "secondary", "rescheduled")], [0, 0, 1]
        )

    def test_postponement_cancel_and_source_failure(self):
        self.add(status=None)
        for n, state in enumerate(("POSTPONED", "CANCELLED"), 1):
            self.db.execute(
                "insert into dd_schedule values('g',?,'2027-01-03',null,null,?,null,'test',?)",
                (n, state, START),
            )
            self.assertEqual(
                self.result()["groups"]["prospective"]["counts"][state.lower()], 1
            )
        self.add("2")
        self.assertIn("g", read_starts(self.db, {}, lambda url: {}))

    def test_bootstrap_reproducible_whole_dates_extremes(self):
        cases = [
            (f"2027-01-{d:02}", str(i), "g", d % 2, float(d % 2), 0.2)
            for d in range(1, 11)
            for i in range(d)
        ]
        a = stats(cases)
        b = stats(cases + cases)
        self.assertEqual(a["days"], 10)
        self.assertAlmostEqual(a["model"]["log_loss"], -math.log(1 - 1e-6))
        self.assertEqual(a["model"]["brier"], 0)
        self.assertEqual(a["model"]["ece"], 0)
        for k in ("by_day", "blocks7"):
            self.assertEqual(a[k], stats(cases)[k])
            for i in range(2):
                self.assertAlmostEqual(a[k]["log_loss"][i], b[k]["log_loss"][i])
        self.assertTrue(
            math.isfinite(stats([("d", "a", "g", 1, 0.0, 1.0)])["model"]["log_loss"])
        )

    def test_no_early_success_or_boundary_relaxation(self):
        s = dict(
            days=90,
            improvement=dict(log_loss=0.001),
            by_day=dict(log_loss=[0.0001, 0.01]),
            blocks7=dict(log_loss=[0.0001, 0.01]),
        )
        self.assertEqual(decision(s, False), "INCONCLUSA")
        self.assertEqual(decision(dict(s, days=89), True), "INCONCLUSA")
        self.assertEqual(decision(s, True), "SUPERIORIDAD_DEMOSTRADA")
        for key in ("blocks7", "by_day"):
            self.assertEqual(
                decision(dict(s, **{key: dict(log_loss=[0, 0.01])}), True),
                "SIN_SUPERIORIDAD_DEMOSTRADA",
            )
        s["improvement"]["log_loss"] = 0.000999
        self.assertEqual(decision(s, True), "SIN_SUPERIORIDAD_DEMOSTRADA")
