import unittest
from data.history_store import connect_history,save_inventory,store_season
from data.history_profiles import init_profiles
from data.scenario_readiness import build_readiness


class ReadinessTests(unittest.TestCase):
    def test_inventory_and_certified_vs_unknown(self):
        db=connect_history(":memory:")
        self.addCleanup(db.close)
        init_profiles(db)
        save_inventory(db,"2026-12-30",[
            {"espn_player_id":"a","full_name":"A","identity_status":"ESPN_ONLY"},
            {"espn_player_id":"b","full_name":"B","identity_status":"ESPN_ONLY"},
            {"nba_player_id":9,"full_name":"C","identity_status":"NBA_ONLY"}])
        store_season(db,"a",2027,"REGULAR","2026-12-29",[],0,"fixture")
        r=build_readiness(db,"2026-12-29",2027)
        self.assertEqual(r["inventory"],3)
        self.assertEqual(r["status_counts"],{"CURRENT_REGULAR_RECONCILED":1,"PENDING_COVERAGE":1,"NO_ESPN_ID":1})
        self.assertEqual(r["career_certified"],0)
        self.assertEqual(r["players_with_reconciled_scope"],1)
