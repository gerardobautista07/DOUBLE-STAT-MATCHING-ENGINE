import unittest
from datetime import date
from data.history_store import connect_history
from data.history_index import init_index
from sports_probability.retrospective import verify_prefix


class TestRetrospective(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        init_index(self.db)
        for event, day, dd in (("e1","2026-12-01",1),("e2","2026-12-03",0)):
            self.db.execute("INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                ("1",event,2027,"REGULAR",day,day+"T20:00:00-05:00","2","3","HOME",dd,"ESPN_BOXSCORE"))
            self.db.execute("INSERT INTO gamelog_index VALUES (?,?,?,?,?,?,?,?,?)",
                ("1",2027,"2026-12-05",event,day,"REGULAR","3","HOME",dd))
        self.db.execute("INSERT INTO season_coverage (espn_player_id,season_end,season_type,cutoff,observed_games,expected_games,reference,status) VALUES (?,?,?,?,?,?,?,?)",
            ("1",2027,"REGULAR","2026-12-05",2,2,"test-reference","COUNT_RECONCILED"))
        self.db.execute("INSERT INTO gamelog_index_audit VALUES (?,?,?,?,?)",
            ("1",2027,"2026-12-05","INDEXED_PARTIAL",'{"skipped":{}}'))

    def verify(self):
        return verify_prefix(self.db,aid="1",year=2027,kind="REGULAR",target_date=date(2026,12,3))

    def test_prefix_excludes_target(self):
        result = self.verify()
        self.assertEqual(result["status"],"RETROSPECTIVE_PREFIX_MATCHED")
        self.assertEqual((result["games"],result["dd"]),(1,1))
        self.assertFalse(result["point_in_time_verified"])

    def test_equal_count_wrong_identity(self):
        self.db.execute("UPDATE gamelog_index SET event_id='wrong' WHERE event_id='e1'")
        self.assertEqual(self.verify()["status"],"NO_VERIFIED_ANCHOR")

    def test_wrong_dd(self):
        self.db.execute("UPDATE gamelog_index SET dd=0 WHERE event_id='e1'")
        self.assertEqual(self.verify()["status"],"NO_VERIFIED_ANCHOR")

    def test_partial_anchor(self):
        self.db.execute("UPDATE season_coverage SET status='PARTIAL'")
        self.assertEqual(self.verify()["status"],"NO_VERIFIED_ANCHOR")

    def test_unknown_block(self):
        self.db.execute("UPDATE gamelog_index_audit SET audit_json=?", ('{"skipped":{"unrecognized_block":1}}',))
        self.assertEqual(self.verify()["status"],"NO_VERIFIED_ANCHOR")
