"""H.2.4.2 freeze. Revisit tree IDs only during an authorized engine change."""

import hashlib
import json
import subprocess
import unittest
from pathlib import Path

from data.watchdog import ledger


class Preservation(unittest.TestCase):
    def test_frozen_trees(self):
        for directory, expected in {
            "models": "cc113b674a9ab21dc7603a7f16a2b2dd2e72b334",
            "sports_probability": "73ecc1c578bf9df35fb88cb818a21077e4c8b804",
            "engine": "bfbe63f1508785212c1caa0c955b07755666e6ca",
        }.items():
            self.assertEqual(
                subprocess.check_output(
                    ["git", "rev-parse", "HEAD:" + directory], text=True
                ).strip(),
                expected,
            )
            subprocess.run(
                ["git", "diff", "--exit-code", "HEAD", "--", directory], check=True
            )

    def test_original_ledger(self):
        for name, digest in json.loads(
            Path("reports/H2.4.2-baseline.json").read_text()
        ).items():
            self.assertEqual(
                hashlib.sha256(
                    (Path("reports/ledger") / name).read_bytes()
                ).hexdigest(),
                digest,
            )
        db = ledger()
        self.addCleanup(db.close)
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

    def test_original_protocol_retains_90_and_amendment_is_fixed(self):
        from data.weekly import MINIMUM_DAYS

        protocol = Path("reports/H2.4.1-B-protocol.md").read_bytes()
        self.assertIn("Mínimo 90 jornadas prospectivas", protocol.decode())
        self.assertEqual(
            hashlib.sha256(protocol).hexdigest(),
            "6711ee657ec72608bc8b96f1b5f51de7e5b842f485e43364e00333dc5edf4ee4",
        )
        self.assertEqual(MINIMUM_DAYS, 80)
