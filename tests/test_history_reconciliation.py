from datetime import date
import unittest
from data.history_reconciliation import reviewed_lebron_corrections, save_reviewed_corrections, REFERENCES, ESPN_TEAMS
from data.nba_history_crosscheck import CASES
from data.history_store import connect_history, save_inventory, store_season
from data.history_queries import query_dd


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"espn_player_id":"1966","event_id":espn,"season_end":2018,"season_type":"REGULAR",
             "game_date":day,"game_timestamp":day+"T20:00:00-04:00","team_id":"5",
             "opponent_id":ESPN_TEAMS[rival],"location":location,"dd":0,"source":"ESPN_BOXSCORE"}
            for espn,nba,day,rival,location,dd in CASES if espn in REFERENCES]

    def test_preserve_raw_and_effective_dd(self):
        corrections = reviewed_lebron_corrections(self.rows)
        self.assertEqual(len(corrections),3)
        db = connect_history(":memory:")
        self.addCleanup(db.close)
        save_inventory(db,"2026-12-30",[{"espn_player_id":"1966","nba_player_id":2544,
            "full_name":"LeBron James","identity_status":"NAME_MATCH_PENDING_VERIFICATION"}])
        store_season(db,"1966",2018,"REGULAR","2018-04-12",self.rows,3,"fixture")
        save_reviewed_corrections(db,corrections)
        self.assertEqual(db.execute("SELECT SUM(dd) FROM player_games").fetchone()[0],0)
        self.assertEqual(query_dd(db,"1966",[2018],["REGULAR"],"2018-04-12")["dd"],3)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM game_dd_reconciliation").fetchone()[0],3)

    def test_mismatch_rejects_correction(self):
        self.rows[0]["location"]="AWAY" if self.rows[0]["location"]=="HOME" else "HOME"
        with self.assertRaises(ValueError):
            reviewed_lebron_corrections(self.rows)

    def test_missing_event_rejected(self):
        with self.assertRaises(ValueError):
            reviewed_lebron_corrections(self.rows[:-1])

    def test_already_correct_no_override(self):
        self.rows[0]["dd"]=1
        self.assertEqual(len(reviewed_lebron_corrections(self.rows)),2)
