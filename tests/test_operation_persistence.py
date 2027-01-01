"""Persistence regressions. All writes stay in disposable directories."""

from datetime import datetime
from pathlib import Path
import json
import lzma
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from data.history_store import connect_history
from data.history_sync import SCHEMA
from data.operation_report import publish, restore, compact
from data.prospective import EAST, TABLES, register, sync_ledger
from data.sports_inputs import prepare
from engine.universal import export


class Persistence(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        prepare(self.db)

    @patch("data.prospective.datetime")
    def test_empty_schedule_archives_result_incident_and_revision_twice(self, clock):
        clock.now.return_value = datetime(2026, 12, 20, 12, tzinfo=EAST)
        g = dict(game_id="g", game_date="2026-12-21", team_id="1", opponent_id="2")
        p = dict(player_id="p", espn_player_id="1", cutoff="2026-12-19", next_game=g)
        row = dict(
            player=p, sports=dict(probability=0.1), grade=None, availability="Unknown"
        )
        register(self.db, row)
        row["sports"]["probability"] = 0.2
        register(self.db, row)
        g["game_date"] = "2026-12-22"
        register(self.db, row)
        clock.now.return_value = datetime(2026, 12, 23, 12, tzinfo=EAST)
        self.db.execute(
            "INSERT INTO player_games VALUES('1','g',2027,'REGULAR','2026-12-21','2026-12-21T20:00:00-05:00','1','2','HOME',1,'ESPN_BOXSCORE')"
        )
        self.db.execute("INSERT INTO sports_game_stats VALUES('1','g',11,10,1,1200,1)")
        self.db.execute("INSERT INTO dd_team VALUES ('1','BOS')")
        self.db.execute("INSERT INTO dd_team VALUES ('2','CLE')")
        p.update(
            next_game=None,
            team="BOS",
            full_name="Player",
            birth_date=None,
            identity_status="VERIFIED",
        )
        self.db.execute(
            "INSERT INTO dd_snapshot VALUES (?,?,?,?,?,?,?)",
            ("2026-12-23", "2026-12-22", "1", json.dumps(p), "PENDING", None, "{}"),
        )
        ledger = self.root / "ledger"
        out = self.root / "out"
        (self.root / "cobertura.json").write_text(
            json.dumps(dict(espn_teams=30, candidates=1))
        )
        (self.root / "cdn.json").write_text("{}")
        for count in (4, 0):
            summary = export(
                self.db, "2026-12-23", self.root / "universal", freeze=True
            )
            self.assertEqual(sync_ledger(self.db, ledger, True), count)
            publish(self.root, out)
            self.assertEqual(
                json.loads((out / "evidencia.json").read_text())["slate"],
                "NO_FUTURE_GAMES",
            )
            saved = json.loads((out / "resumen.json").read_text())["prospective"]
            self.assertEqual(
                [saved[k] for k in ("scored", "incidents", "revisions")], [1, 1, 1]
            )
            self.assertEqual(summary["roster"], 1)
        clean = connect_history(":memory:")
        self.addCleanup(clean.close)
        self.assertEqual(sync_ledger(clean, ledger, True), 0)
        for table in TABLES:
            sql = f"SELECT * FROM {table} ORDER BY rowid"
            self.assertEqual(
                self.db.execute(sql).fetchall(), clean.execute(sql).fetchall()
            )
        (batch,) = ledger.glob("*.xz")
        (ledger / "copy.jsonl").write_bytes(lzma.decompress(batch.read_bytes()))
        with self.assertRaisesRegex(ValueError, "Duplicate ledger"):
            sync_ledger(clean, ledger)

    def test_roundtrip_and_mismatch(self):
        files = {
            "jugadores.jsonl": '{"nombre":"López"}\n'.encode(),
            "jornada.csv": b"\xef\xbb\xbfA,B\r\n",
        }
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        compact(self.root)
        target = self.root / "restored"
        for _ in range(2):
            restore(self.root, target)
            for name, data in files.items():
                self.assertEqual((target / name).read_bytes(), data)
        (self.root / "jornada.csv.xz").write_bytes(lzma.compress(b"changed"))
        with self.assertRaises(ValueError):
            restore(self.root, self.root / "bad")
