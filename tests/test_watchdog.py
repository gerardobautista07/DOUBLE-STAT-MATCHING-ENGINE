import sqlite3
import unittest
from datetime import timedelta

from data.prospective import schema
from data.watchdog import games, inspect_game, executions, publish, parse, HOUR, ledger


class Watchdog(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        schema(self.db)
        self.start = parse("2027-01-01T22:00:00Z")
        self.day = "2027-01-01"
        self.db.execute(
            "INSERT INTO dd_starts VALUES('1',?,?,?,?)",
            (self.day, self.start.isoformat(), "ESPN", self.start.isoformat()),
        )

    def forecast(self, delta=-1):
        self.db.execute(
            "INSERT INTO frozen_dd VALUES('p','1',?,?,?)",
            (
                self.day,
                (self.start + delta * HOUR).isoformat(),
                '{"sports":{"probability":null}}',
            ),
        )

    def check_game(self, delay, state="STATUS_FINAL"):
        return inspect_game(self.db, "1", self.day, self.start + delay, state)

    def test_missed_slate_without_any_job(self):
        self.assertEqual(games(self.db, self.start, lambda _: dict(events=[])), {})
        event = dict(
            id="1",
            season=dict(type=2),
            date=self.start.isoformat(),
            status=dict(type=dict(name="STATUS_IN_PROGRESS")),
        )
        self.assertIn(
            "ausencia/1", games(self.db, self.start, lambda _: dict(events=[event]))
        )
        self.forecast(0)
        self.assertIn("ausencia/1", self.check_game(HOUR))
        for state in ("STATUS_POSTPONED", "STATUS_CANCELLED"):
            self.assertEqual(self.check_game(37 * HOUR, state), {})

    def test_abstention_counts_as_capture_dnp_as_result(self):
        self.forecast()
        self.assertEqual(self.check_game(36 * HOUR - timedelta(seconds=1)), {})
        self.assertIn("pendientes/1", self.check_game(36 * HOUR))
        self.db.execute(
            "INSERT INTO dd_results VALUES('p','1',?,?,'DNP',NULL,NULL,'ESPN')",
            (self.day, self.start.isoformat()),
        )
        self.assertEqual(self.check_game(37 * HOUR), {})

    def test_no_clock_no_expiry(self):
        box = {"header": {"id": "2", "competitions": [{"id": "2"}]}}
        self.assertEqual(
            list(
                inspect_game(
                    self.db, "2", self.day, self.start + 40 * HOUR, None, lambda _: box
                )
            ),
            ["inicio/2"],
        )

    def test_missing_cron_and_failed_publish(self):
        now = parse("2027-01-01T04:41:00Z")
        self.assertEqual(len(executions("jornada", [], now)), 1)
        run = dict(
            id=1,
            event="schedule",
            created_at="2027-01-01T02:42:00Z",
            status="completed",
            conclusion="success",
            html_url="run",
        )
        self.assertFalse(executions("jornada", [run], now))
        run["conclusion"] = "failure"
        self.assertIn(
            "ejecución/publicación/jornada", executions("jornada", [run], now)
        )

    def test_one_issue_no_repeat_resolve_reopen(self):
        issues = []
        writes = []

        def request(path, payload=None, method="POST"):
            if payload is None:
                return [issues]
            writes.append(method)
            if method == "POST":
                issues.append(dict(number=3, state="open", **payload))
            else:
                self.assertEqual(path, "issues/3")
                issues[0].update(payload)

        for findings in (
            {},
            {"ledger": "error"},
            {"ledger": "error"},
            {},
            {},
            {"ledger": "error"},
        ):
            publish(findings, self.start, request)
        self.assertEqual(writes, ["POST", "PATCH", "PATCH"])
        self.assertEqual(issues[0]["state"], "open")
        self.assertIn("Resuelta", issues[0]["body"])

    def test_real_ledger_idempotent_with_legacy(self):
        db = ledger()
        self.addCleanup(db.close)
        self.assertEqual(
            db.execute(
                """SELECT count(*) FROM frozen_dd WHERE
        json_extract(payload,'$.season') IS NULL OR json_extract(payload,'$.competition') IS NULL"""
            ).fetchone()[0],
            180,
        )

    def test_later_slot_does_not_hide_gap(self):
        now = parse("2027-01-01T04:41:00Z")
        run = dict(
            id=1,
            event="schedule",
            created_at="2027-01-01T03:42:00Z",
            status="completed",
            conclusion="success",
            html_url="run",
        )
        self.assertEqual(len(executions("jornada", [run], now)), 1)

    def test_season_reminder_never_writes_evidence(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from data.watchdog import close_due

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "season_close.json"
            self.assertFalse(close_due(parse("2027-04-01T03:59:59Z"), path))
            self.assertTrue(close_due(parse("2027-04-01T04:00:00Z"), path))
            self.assertFalse(path.exists())

    def test_missing_source_does_not_resolve_open_result(self):
        issue = {
            "title": "DD · Incidencias operativas",
            "number": 4,
            "state": "open",
            "body": '## Alertas activas\n~~~json\n{"pendientes/9":"36 h"}\n~~~\n## Historial\n',
        }

        def request(path, payload=None, method="POST"):
            if payload is None:
                return [[issue]]
            issue.update(payload)

        publish({"fuente/acta/9": "HTTPError"}, self.start, request)
        self.assertIn("pendientes/9", issue["body"])
        self.assertNotIn("Resuelta", issue["body"])
