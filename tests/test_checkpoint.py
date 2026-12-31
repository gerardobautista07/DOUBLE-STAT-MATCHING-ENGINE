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
