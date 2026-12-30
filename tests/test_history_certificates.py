from datetime import date,timedelta
import unittest
from data.history_store import connect_history,save_inventory,store_season
from data.history_index import init_index,store_index
from data.history_certificates import certify_giddey_rookie

class CertificateTests(unittest.TestCase):
    def setUp(self):
        self.db=connect_history(":memory:")
        self.addCleanup(self.db.close)
        init_index(self.db)
        save_inventory(self.db,"2026-12-30",[
            {"espn_player_id":"4871145","full_name":"Josh Giddey","identity_status":"ESPN_ONLY"}])
        self.cutoff="2026-12-29"
        self.rows=[]
        for i in range(54):
            day=(date(2021,10,20)+timedelta(days=i)).isoformat()
            self.rows.append({"espn_player_id":"4871145","event_id":str(i),"season_end":2022,
                "season_type":"REGULAR","game_date":day,"game_timestamp":day+"T20:00:00-05:00",
                "team_id":"1","opponent_id":"2","location":"HOME","dd":int(i<16),
                "source":"ESPN_BOXSCORE"})
    def seed(self):
        store_season(self.db,"4871145",2022,"REGULAR",self.cutoff,self.rows)
        store_index(self.db,"4871145",2022,self.cutoff,self.rows,{})
    def test_certificate_check_counts_and_debut(self):
        self.seed()
        result=certify_giddey_rookie(self.db,self.cutoff)
        self.assertEqual((result["games"],result["dd"],result["verified_debut_date"]),(54,16,"2021-10-20"))
        self.assertFalse(result["career_complete"])
    def test_wrong_dd_rejected(self):
        self.rows[0]["dd"]=0
        self.seed()
        with self.assertRaises(ValueError):
            certify_giddey_rookie(self.db,self.cutoff)
    def test_wrong_context_rejected(self):
        self.seed()
        self.db.execute("UPDATE gamelog_index SET opponent_id='3' WHERE event_id='0'")
        with self.assertRaises(ValueError):
            certify_giddey_rookie(self.db,self.cutoff)
