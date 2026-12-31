import tempfile
import unittest
from pathlib import Path
from sports_probability.bulk_audit import audit


class TestBulkAudit(unittest.TestCase):
    def test_nba(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"nba.csv"
            p.write_text("player_id,game_id,game_date,season_type,pts,reb,ast\n"
                         "1,0022400001,2024-10-22,Regular Season,20,10,3\n"
                         "1,0022400001,2024-10-22,Regular Season,20,10,3\n"
                         "2,0022400001,2024-10-22,Regular Season,8,9,2\n"
                         "3,0022400001,2024-10-22,Regular Season,-1,10,3\n")
            r=audit(p,"NBA")
            self.assertEqual(r["counts"],{"raw":4,"candidate":2,"candidate_dd":1,"duplicate":1,"invalid":1})
            self.assertFalse(r["season_complete"])

    def test_espn(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"espn.csv"
            p.write_text("athlete_id,game_id,game_date,season_type,points,rebounds,assists,did_not_play\n"
                         "1,100,2024-10-22,2,10,10,0,FALSE\n"
                         "2,100,2024-10-22,2,,,,TRUE\n"
                         "3,100,2024-10-22,2,10,10,0,NA\n")
            r=audit(p,"ESPN")
            self.assertEqual(r["counts"],{"raw":3,"candidate":1,"candidate_dd":1,"dnp":1,"unknown_participation":1})

    def test_missing_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.csv"
            p.write_text("player_id,game_id\n1,2\n")
            with self.assertRaises(ValueError):
                audit(p,"NBA")
