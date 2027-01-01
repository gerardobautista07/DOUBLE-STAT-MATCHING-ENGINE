import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from data import propline_audit as audit

AT = audit.instant("2027-01-01T12:00:00Z")


class PropLineAudit(unittest.TestCase):
    def test_decimal_and_missing(self):
        self.assertEqual(audit.decimal(-200), 1.5)
        self.assertEqual(audit.decimal(150), 2.5)
        for p in (None, True, 0, 99, "100"):
            self.assertIsNone(audit.decimal(p))

    def test_shapes(self):
        for name, point, expected in [
            ("Yes", None, "yes"),
            ("No", None, "no"),
            ("Player", None, "yes"),
            ("Over", 0.5, "yes"),
            ("Under", 0.5, "no"),
            ("Over", 1.5, None),
            ("Other", None, None),
        ]:
            self.assertEqual(
                audit.side(dict(name=name, point=point, description="Player")), expected
            )

    def test_age_suspension_and_price(self):
        market = dict(last_update=AT.isoformat(), suspended_at="time")
        errors = audit.quality(
            market,
            dict(price=100, price_decimal=4, last_seen_at="2027-01-01T11:54:59Z"),
            AT,
        )
        self.assertEqual(
            set(errors), {"decimal_difference", "suspended", "stale", "not_latest"}
        )
        self.assertIn("time_unknown", audit.quality(market, {}, AT))
        self.assertIn("missing_price", audit.quality(market, {}, AT))

    def test_exact_fixture_ids_and_conflicts(self):
        item = dict(
            name="Yes",
            description="Player",
            price=120,
            player_id="nba:5",
            player_team="A",
            last_seen_at=AT.isoformat(),
        )
        market = dict(
            key=audit.MARKET,
            last_update=AT.isoformat(),
            outcomes=[item, dict(item, price=150)],
        )
        game = dict(
            sport_key="basketball_nba",
            home_team="A",
            away_team="B",
            commence_time=AT.isoformat(),
            bookmakers=[dict(key="fanduel", markets=[market])],
        )
        fixtures = {("a", "b"): ("game", AT, {"a": "1", "b": "2"})}
        self.assertIsNone(audit.fixture(dict(game, live=True), fixtures))
        self.assertIsNone(audit.fixture(dict(game, espn_event_id="other"), fixtures))
        for tid, key in [
            ("1", "conflicting_groups"),
            ("2", "team_conflict_or_unknown"),
        ]:
            with redirect_stdout(io.StringIO()) as log:
                self.assertFalse(
                    audit.audit([game], fixtures, {"nba:5": (tid, "Player")}, AT)
                )
            result = json.loads(log.getvalue().splitlines()[0].removeprefix("AUDIT "))
            self.assertGreater(result["flags"][key], 0)
            self.assertNotIn("Player", log.getvalue())

    def test_header_only_and_no_response_dump(self):
        with patch.dict(os.environ, PROPLINE_API_KEY="dummy-test-only"), patch.object(
            audit, "build_opener"
        ) as opener, redirect_stdout(io.StringIO()) as log:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.headers = {"X-Daily-Used": "3"}
            response.status = 200
            response.read.return_value = b'[{"name":"private"}]'
            audit.read_api(audit.BULK)
            request = opener.return_value.open.call_args.args[0]
            self.assertNotIn("dummy-test-only", request.full_url + log.getvalue())
            self.assertNotIn("private", log.getvalue())
            self.assertIn("dummy-test-only", request.headers.values())
            with self.assertRaises(ValueError):
                audit.read_api("other")
