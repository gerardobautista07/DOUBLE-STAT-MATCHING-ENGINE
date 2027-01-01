import json
import os
import sqlite3
import unittest
from datetime import timedelta
from urllib.error import HTTPError
from unittest.mock import patch

from data import telegram_dd as tg
from data.prospective import schema

TIP = tg.parse("2027-01-01T22:00:00Z")
STAMP = TIP - timedelta(minutes=20)


def row(pid="42", grade="A+", availability="Probable", event="100"):
    game = dict(
        game_id=event,
        game_date="2027-01-01",
        location="AWAY",
        team_id="1",
        opponent_id="2",
        team="Visitante",
        opponent="Local",
        scheduled_at=TIP.isoformat(),
    )
    hit = dict(
        counter="dd",
        scope=dict(label="HOME"),
        current=117,
        milestone=118,
        expression="DOUBLE DOUBLE",
        cipher="Ordinal",
        path=[],
        value=118,
    )
    group = dict(
        grade=grade,
        primary=True,
        direct_dd=True,
        direct=["milestone", "date"],
        roles=["date", "milestone", "double_double"],
        value=118,
        references=[["milestone", 0]],
    )
    return dict(
        grade=grade,
        availability=availability,
        warnings=[],
        player=dict(full_name="Jugador", espn_player_id=pid, next_game=game),
        sports=dict(probability=0.35),
        analysis=dict(ranked_links=[group], milestone_evidence=[hit]),
    )


class Telegram(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        schema(self.db)
        env = patch.dict(os.environ, {"GITHUB_RUN_ID": "123"})
        env.start()
        self.addCleanup(env.stop)

    def test_exact_format_cdmx(self):
        r = row()
        self.assertEqual(
            tg.message(r, STAMP, TIP),
            """🏀 NBA | DOUBLE DOUBLE

🎯 DD SIGNAL — A+

Local vs Visitante
🕐 15:40 CDMX | Inicio 16:00

👤 Jugador
📊 DD si juega: 35.00%
🩺 Probable

🔢 GEMATRIC MATCH
• DD · local · 117 → 118
• DOUBLE DOUBLE (Ordinal) = 118""",
        )
        for p in (None, -1, 1.1, float("nan"), True):
            r["sports"]["probability"] = p
            self.assertIn("DD si juega: No disponible", tg.message(r, STAMP, TIP))

    def test_math_and_time_do_not_import_low_grade(self):
        r = row()
        a = r["analysis"]
        g = a["ranked_links"][0]
        a["ranked_links"].append(dict(g, grade="B", references=[["date", 999]]))
        a["temporal_evidence"] = [
            dict(
                temporal_role="since_debut",
                start_date="2025-03-26",
                end_date="2027-01-02",
                operation="days",
                input_value=647,
                value=118,
                path=[dict(operation="PRIME_INDEX", input=647, output=118)],
                expression="DOUBLE DOUBLE",
                cipher="Ordinal",
            )
        ]
        g["references"].append(["date", 0])
        text = tg.connections(a)
        self.assertIn("PRIME_INDEX(647) = 118", text)
        self.assertIn("desde el debut", text)
        self.assertEqual(text.count("Ordinal"), 1)

    def test_cutoff(self):
        for minutes, expected in [
            (23, False),
            (22.5, True),
            (20, True),
            (17, True),
            (0, False),
            (-1, False),
        ]:
            self.assertEqual(tg.window(TIP - timedelta(minutes=minutes), TIP), expected)

    def test_verified_delay_and_reprogramming(self):
        game = row()["player"]["next_game"]
        status = dict(type=dict(name="STATUS_SCHEDULED", state="pre", completed=False))
        fixture = dict(
            id="100",
            date=TIP.isoformat(),
            status=status,
            competitors=[dict(homeAway="away", id="1"), dict(homeAway="home", id="2")],
        )
        item = dict(fixture, competitions=[fixture])
        summary = dict(header=dict(id="100", competitions=[fixture]))

        def fetch(url):
            return summary if "summary" in url else dict(events=[item])

        self.assertEqual(tg.verify(game, fetch), TIP)
        status["type"]["name"] = "STATUS_DELAYED"
        later = TIP + timedelta(minutes=30)
        item["date"] = later.isoformat()
        self.assertIsNone(tg.verify(game, fetch))
        fixture["date"] = item["date"]
        self.assertEqual(tg.verify(game, fetch), later)
        summary["plays"] = [{}]
        self.assertIsNone(tg.verify(game, fetch))
        summary["plays"] = []
        for state in (
            "STATUS_FINAL",
            "STATUS_CANCELED",
            "STATUS_POSTPONED",
            "STATUS_IN_PROGRESS",
        ):
            status["type"]["name"] = state
            self.assertIsNone(tg.verify(game, fetch))
        status["type"]["name"] = "STATUS_SCHEDULED"
        item["date"] = fixture["date"] = (TIP + timedelta(days=1)).isoformat()
        self.assertIsNone(tg.verify(game, fetch))

    def test_slate_both_teams_no_limit_and_out(self):
        for i in range(120):
            grade = ["S", "A+", "A", "B", "C"][i % 5]
            state = (*tg.STATES, "Out")[i % 6]
            r = row(str(i), grade, state)
            g = r["player"]["next_game"]
            if i % 2:
                g.update(location="HOME", team_id="2", opponent_id="1")
            payload = dict(
                team=g["team_id"],
                opponent=g["opponent_id"],
                sports=r["sports"],
                grade=grade,
                availability=state,
            )
            self.db.execute(
                "insert into frozen_dd values(?,?,?,?,?)",
                (str(i), "100", g["game_date"], STAMP.isoformat(), json.dumps(payload)),
            )
            self.assertEqual(
                tg.eligible(r, self.db), grade in ("S", "A+", "A") and state != "Out"
            )
        self.db.execute(
            "insert into dd_schedule values('100',1,'2027-01-01',NULL,'2027-01-02','RESCHEDULED',NULL,'ESPN',?)",
            (STAMP.isoformat(),),
        )
        self.assertFalse(tg.eligible(row("0", "S", "Available"), self.db))

    def test_priority(self):
        rows = [
            row("1", "A"),
            row("3", "S"),
            row("2", "A+"),
            row("4", "A"),
            row("5", "A"),
        ]
        rows[-1]["sports"]["probability"] = 1
        rows[-1]["analysis"]["ranked_links"][0]["primary"] = False
        rows[-2]["sports"]["probability"] = 0.6
        self.assertEqual(
            [r["player"]["espn_player_id"] for r in sorted(rows, key=tg.priority)],
            ["3", "2", "4", "1", "5"],
        )

    def test_reservation_race_restart_and_simultaneous_games(self):
        files = {}

        def api(path, body=None):
            name = path.split("?")[0]
            if not body:
                if name not in files:
                    raise HTTPError(path, 404, "missing", {}, None)
                return files[name]
            if files.get(name, {}).get("sha") != body.get("sha"):
                raise HTTPError(path, 409, "conflict", {}, None)
            files[name] = dict(sha=str(len(files) + 1), content=body["content"])
            return dict(content=files[name])

        first, second = tg.Journal("100", api), tg.Journal("100", api)
        self.assertEqual(first.reserve(["42"]), ["42"])
        with self.assertRaises(HTTPError):
            second.reserve(["42"])
        self.assertFalse(tg.Journal("100", api).reserve(["42"]))
        self.assertEqual(tg.Journal("101", api).reserve(["42"]), ["42"])
        first.entries["42"]["status"] = "UNCERTAIN"
        first.save()
        self.assertFalse(tg.Journal("100", api).reserve(["42"]))

    def test_long_unicode_and_failure(self):
        text = "🏀 DD\n" * 4000
        parts = tg.parts(text)
        self.assertTrue(all(len(t.encode("utf-16-le")) <= 8192 for t in parts))
        self.assertEqual("".join(t.split("\n", 1)[1] for t in parts), text)
        state = {}
        posted = []

        def post(chunk):
            posted.append(chunk)
            return "UNCERTAIN"

        tg.deliver(state, text, lambda: True, post, lambda _: None)
        self.assertEqual(len(posted), 1)
        self.assertEqual(state["status"], "UNCERTAIN")
        tg.deliver(state, text, lambda: False, post, lambda _: None)
        self.assertEqual(len(posted), 1)

    def test_no_secrets_no_reservation_and_timeout(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(
            tg, "Journal"
        ) as store:
            with self.assertRaises(RuntimeError):
                tg.main("test")
            store.assert_not_called()
        with patch.dict(
            os.environ, dict(TELEGRAM_BOT_TOKEN="dummy", TELEGRAM_CHAT_ID="dummy")
        ), patch.object(tg, "request", side_effect=TimeoutError):
            self.assertEqual(tg.send("test"), "UNCERTAIN")

    def test_window_fetch_once_for_simultaneous_fixtures(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        games = {k: row(event=k)["player"]["next_game"] for k in ("100", "101")}
        board = dict(
            events=[
                dict(id=k, date=TIP.isoformat(), status={"type": {"state": "pre"}})
                for k in games
            ]
        )
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "result"
            with patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}), patch.object(
                tg, "now", return_value=STAMP
            ), patch.object(tg, "request", return_value=board) as fetch:
                tg.gate(dict(run="123", fixtures=games), "live")
                fetch.assert_called_once()
                self.assertEqual(output.read_text(), "artifact=123\n")

    def test_simultaneous_dispatch_all_before_tip(self):
        from unittest.mock import Mock

        stores = {}
        sent = []

        def store(key):
            if key not in stores:
                obj = tg.Journal.__new__(tg.Journal)
                obj.entries = {}
                obj.save = Mock()
                stores[key] = obj
            return stores[key]

        def deliver(entry, text, guard, post):
            self.assertTrue(guard())
            self.assertTrue(any(s.save.called for s in stores.values()))
            sent.append(text)
            entry["status"] = "CONFIRMED"

        with patch.object(tg, "verify", return_value=TIP), patch.object(
            tg, "now", return_value=STAMP
        ), patch.object(tg, "deliver", side_effect=deliver), patch("builtins.print"):
            for _ in range(2):
                for event in ("100", "101"):
                    self.assertTrue(
                        tg.dispatch(
                            event,
                            [row(str(i), event=event) for i in range(35)],
                            store,
                            audience={"alias": "123"},
                        )
                    )
        self.assertEqual(len(sent), 70)


class PrivateRecipients(unittest.TestCase):
    def setUp(self):
        self.primary = "1234567890"
        self.extra = "9876543210"
        self.token = "dummy-secret-for-tests"
        env = patch.dict(
            os.environ,
            dict(
                TELEGRAM_CHAT_ID=self.primary,
                TELEGRAM_BOT_TOKEN=self.token,
                GITHUB_RUN_ID="777",
            ),
            clear=True,
        )
        env.start()
        self.addCleanup(env.stop)

    def test_single_absent_empty_and_duplicates(self):
        default = tg.recipients()
        self.assertEqual(list(default.values()), [self.primary])
        for value in ("", "   ,\r\n, ", self.primary + ", 0" + self.primary):
            os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = value
            self.assertEqual(tg.recipients(), default)

    def test_mixed_ids_and_stable_aliases(self):
        os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = (
            f"  {self.extra},,\n{self.primary}\r\n2345678901 , {self.extra} "
        )
        first = tg.recipients()
        self.assertEqual(list(first.values()), [self.primary, self.extra, "2345678901"])
        os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = "2345678901, " + self.extra
        self.assertEqual(first, tg.recipients())
        self.assertEqual(len(set(first)), 3)

    def test_only_private_numeric_ids(self):
        for invalid in ("0", "-1000234567890", "@channel", "١٢٣", str(2**52), "bad"):
            with self.subTest(invalid=invalid), patch("builtins.print") as log:
                os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = invalid
                self.assertEqual(list(tg.recipients().values()), [self.primary])
                self.assertNotIn(invalid, str(log.call_args))
                with patch.dict(os.environ, dict(TELEGRAM_CHAT_ID=invalid)):
                    with self.assertRaises(ValueError):
                        tg.recipients()

    def test_parts_failure_isolation_restart_and_privacy(self):
        from copy import deepcopy
        from io import StringIO
        from contextlib import redirect_stdout

        os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = self.extra
        a, b = tg.recipients()
        snapshots = []
        legacy = {"99": {"status": "CONFIRMED", "parts": 1, "confirmed": 1}}

        def store(event):
            journal = tg.Journal.__new__(tg.Journal)
            journal.entries = deepcopy(snapshots[-1] if snapshots else legacy)
            journal.save = lambda: snapshots.append(deepcopy(journal.entries))
            return journal

        calls = []

        def api(url, body):
            self.assertTrue(snapshots)
            calls.append((body["chat_id"], body["text"]))
            if len(calls) == 2:
                raise TimeoutError(url + self.primary)
            return {"ok": True, "result": {"message_id": 3}}

        log = StringIO()
        with patch.object(tg, "request", side_effect=api), patch.object(
            tg, "verify", return_value=TIP
        ), patch.object(tg, "now", return_value=STAMP), patch.object(
            tg.time, "sleep"
        ), patch.object(
            tg, "message", return_value="x" * 9000
        ), redirect_stdout(
            log
        ):
            self.assertFalse(tg.dispatch("100", [row("99"), row()], store))
            os.environ["TELEGRAM_EXTRA_CHAT_IDS"] += ",2345678901"
            self.assertTrue(tg.dispatch("100", [row("99"), row()], store))
        self.assertEqual(len(snapshots), 2)
        reserved = snapshots[0]["42"]["recipients"]
        for alias in (a, b):
            self.assertEqual(reserved[alias]["part_status"], ["RESERVED"] * 3)
        final = snapshots[-1]["42"]["recipients"]
        self.assertEqual(
            final[a]["part_status"], ["CONFIRMED", "UNCERTAIN", "NOT_SENT"]
        )
        self.assertEqual(final[b]["part_status"], ["CONFIRMED"] * 3)
        self.assertEqual([x for x, _ in calls], [self.primary] * 2 + [self.extra] * 3)
        self.assertEqual([s for _, s in calls[:2]], [s for _, s in calls[2:4]])
        self.assertEqual(snapshots[-1]["99"], legacy["99"])
        for secret in (self.primary, self.extra, self.token):
            self.assertNotIn(secret, log.getvalue() + json.dumps(snapshots))
        for alias in (a, b):
            self.assertIn(alias, log.getvalue())

    def test_original_test_never_replayed_to_new_recipients(self):
        os.environ["TELEGRAM_EXTRA_CHAT_IDS"] = self.extra
        original = json.loads(tg.Path("reports/notifications/test-v1.json").read_text())
        journal = tg.Journal.__new__(tg.Journal)
        journal.entries = original
        with patch.object(tg, "Journal", return_value=journal), patch.object(
            tg, "deliver"
        ) as deliver, patch("builtins.print"):
            tg.main("test")
            deliver.assert_not_called()
