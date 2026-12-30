import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from data.history_import import (
    verify_pilot_bundle, create_pilot_database, PILOT_REFERENCE,
)
from data.history_store import connect_history


class HistoryImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.records = []
        for i in range(82):
            day = (date(2017, 10, 17) + timedelta(days=i)).isoformat()
            self.records.append({
                "event_id": str(i+1), "game_date": day, "game_timestamp": day+"T20:00:00-05:00",
                "season_type": "REGULAR", "team_id": "5", "opponent_id": "2",
                "location": "HOME" if i%2 else "AWAY", "espn_player_id": "1966",
                "season_end": 2018, "source": "ESPN_BOXSCORE", "dd": int(i<52),
            })
        self.bundle = {"espn_player_id": "1966", "season_end": 2018, "season_type": "REGULAR",
                       "cutoff": "2018-04-12", "expected_games": 82, "reference": PILOT_REFERENCE,
                       "definition": "PTS_REB_AST_2_OF_3", "records": self.records}
        self.schedule = [dict(row) for row in self.records]
        self.audit = {"expected_games": 82, "schedule_games": 82, "verified_boxscores": 82, "errors": []}
        self.inventory = [
            {"nba_player_id": 2544, "espn_player_id": "1966", "full_name": "LeBron",
             "identity_status": "NAME_MATCH_PENDING_VERIFICATION"},
            {"nba_player_id": 22, "espn_player_id": None, "full_name": "Other",
             "identity_status": "NBA_ONLY"},
        ]

    def write(self):
        for name, payload in (("lebron-2018-regular-verified.json", self.bundle),
                              ("cleveland-2018-schedule.json", self.schedule),
                              ("lebron-2018-audit.json", self.audit)):
            (self.root / name).write_text(json.dumps(payload), encoding="utf-8")

    def test_import_preserves_inventory_and_all_games(self):
        self.write()
        target = self.root / "pilot.sqlite"
        result = create_pilot_database(self.root, target, self.inventory, "2026-12-29")
        self.assertEqual((result["active_candidates"], result["games"], result["dd"], result["without_dd"]),
                         (2,82,52,30))
        db = connect_history(target)
        try:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0], 82)
        finally:
            db.close()

    def test_dd_mismatch_not_published(self):
        self.records[0]["dd"] = 0
        self.write()
        target = self.root / "pilot.sqlite"
        with self.assertRaisesRegex(ValueError, "DD no conciliados"):
            create_pilot_database(self.root, target, self.inventory, "2026-12-29")
        self.assertFalse(target.exists())

    def test_partial_rejected_no_database(self):
        self.audit["verified_boxscores"] = 81
        self.write()
        target = self.root / "pilot.sqlite"
        with self.assertRaises(ValueError):
            create_pilot_database(self.root, target, self.inventory, "2026-12-29")
        self.assertFalse(target.exists())

    def test_mismatched_event_rejected(self):
        self.records[0]["event_id"] = "wrong"
        self.write()
        with self.assertRaises(ValueError):
            verify_pilot_bundle(self.root)

    def test_existing_database_untouched(self):
        self.write()
        target = self.root / "pilot.sqlite"
        target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            create_pilot_database(self.root, target, self.inventory, "2026-12-29")
        self.assertEqual(target.read_bytes(), b"existing")

    def test_player_not_in_inventory_does_not_publish(self):
        self.write()
        target = self.root / "pilot.sqlite"
        with self.assertRaises(ValueError):
            create_pilot_database(self.root, target, self.inventory[1:], "2026-12-29")
        self.assertFalse(target.exists())


    def test_reviewed_import_preserves_original_and_reconciles_52(self):
        from data.history_reconciliation import REFERENCES, ESPN_TEAMS
        from data.nba_history_crosscheck import CASES
        for row, case in zip(self.records[:3], (c for c in CASES if c[0] in REFERENCES)):
            event, nba, day, rival, location, dd = case
            row.update(event_id=event, game_date=day, game_timestamp=day+"T20:00:00-05:00",
                       opponent_id=ESPN_TEAMS[rival], location=location, dd=0)
        # Avoid collision with synthetic calendar dates.
        for i, row in enumerate(self.records[3:], 3):
            day = (date(2017, 11, 1) + timedelta(days=i)).isoformat()
            row.update(game_date=day,game_timestamp=day+"T20:00:00-05:00")
        self.schedule = [dict(row) for row in self.records]
        self.write()
        target = self.root / "reviewed.sqlite"
        result = create_pilot_database(self.root, target, self.inventory, "2026-12-30", reviewed=True)
        self.assertEqual((result["dd"], result["reviewed_corrections"]), (52,3))
        db = connect_history(target)
        try:
            self.assertEqual(db.execute("SELECT SUM(dd) FROM player_games").fetchone()[0],49)
            self.assertEqual(db.execute("SELECT SUM(dd) FROM effective_player_games").fetchone()[0],52)
        finally:
            db.close()
