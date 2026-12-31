import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from data.checkpoint import restore
from data.prospective import sync_ledger


class Recovery(unittest.TestCase):
    def test_cold_start_and_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.sqlite"
            info = restore(path, Path("recovery"))
            self.assertEqual(info["teams"], 30)
            with self.assertRaises(FileExistsError):
                restore(path, Path("recovery"))
            db = sqlite3.connect(path)
            try:
                sync_ledger(db, Path("reports/ledger"))
                self.assertGreaterEqual(
                    db.execute("SELECT count(*) FROM frozen_dd").fetchone()[0], 460
                )
            finally:
                db.close()

    def test_invalid_checksum_never_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "history.json").write_text(json.dumps({"sha256": "bad"}))
            (root / "history.sqlite.xz").write_bytes(b"corrupt")
            target = root / "history.sqlite"
            with self.assertRaises(ValueError):
                restore(target, root)
            self.assertFalse(target.exists())

    def test_reference_requires_same_espn_team_birth_and_name(self):
        from datetime import date
        from data.history_sources import previous_identities

        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE dd_snapshot(context,snapshot)")
            identity = dict(
                espn_player_id="1",
                espn_team_id="2",
                full_name="Player Test",
                nba_player_id=10,
                nba_team_id=100,
                birth_date="2001-01-01",
                first_year=2021,
                identity_status="VERIFIED",
            )
            db.execute(
                "INSERT INTO dd_snapshot VALUES(?,?)",
                (json.dumps(identity), "2026-12-30"),
            )
            a = dict(id="1", fullName="Player Test", dateOfBirth="2001-01-01")

            def links(tid, athlete):
                return previous_identities(
                    db, {tid: dict(athletes=[athlete])}, date(2026, 12, 31)
                )

            self.assertEqual(links("2", a)["1"]["PERSON_ID"], 10)
            self.assertFalse(links("3", a))
            self.assertFalse(links("2", a | dict(dateOfBirth="2000-01-01")))
            self.assertFalse(links("2", a | dict(fullName="Someone Else")))
