import unittest
from unittest.mock import Mock, patch
from data.history_store import connect_history
from sports_probability.backfill import backfill


class TestSportsBackfill(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.row = dict(espn_player_id="1", event_id="e1", season_end=2027,
                        season_type="REGULAR", game_date="2026-12-01",
                        game_timestamp="2026-12-01T20:00:00-05:00",
                        team_id="2", opponent_id="3", location="HOME",
                        dd=1, source="ESPN_BOXSCORE")
        self.db.execute("INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        tuple(self.row.values()))
        self.db.commit()
        self.fetch = Mock(return_value={})

    def test_resume(self):
        context = {"event_id":"e1","game_date":"2026-12-01"}
        with patch("sports_probability.backfill.event_context",return_value=context), \
             patch("sports_probability.backfill.parse_boxscore",return_value=([self.row],set())), \
             patch("sports_probability.backfill.extract_stats",return_value=[("1","e1",20,10,3,1800,1)]):
            first = backfill(self.db,self.fetch,cutoff="2026-12-29")
            second = backfill(self.db,self.fetch,cutoff="2026-12-29")
        self.assertEqual(first["stored"],1)
        self.assertEqual(second["remaining_rows"],0)
        self.assertEqual(second["events"],[])
        self.fetch.assert_called_once()
        self.assertEqual(self.db.execute("SELECT dd FROM player_games").fetchone()[0],1)

    def test_failure_is_audited(self):
        self.fetch.side_effect = RuntimeError("offline")
        for _ in range(2):
            result = backfill(self.db,self.fetch,cutoff="2026-12-29")
            self.assertEqual(result["remaining_rows"],1)
            self.assertEqual(result["stored"],0)
            self.assertTrue(result["events"][0]["errors"])
        self.assertEqual(self.db.execute("SELECT attempts FROM sports_backfill_audit").fetchone()[0],2)

    def test_cutoff(self):
        result = backfill(self.db,self.fetch,cutoff="2026-11-30")
        self.assertEqual(result["events"],[])
        self.fetch.assert_not_called()

    def test_conflicting_context(self):
        context = {"event_id":"e1","game_date":"2026-12-01"}
        with patch("sports_probability.backfill.event_context",return_value=context), \
             patch("sports_probability.backfill.parse_boxscore",return_value=([dict(self.row,dd=0)],set())):
            result = backfill(self.db,self.fetch,cutoff="2026-12-29")
        self.assertEqual(result["stored"],0)
        self.assertEqual(result["remaining_rows"],1)
        self.assertTrue(result["events"][0]["errors"])
