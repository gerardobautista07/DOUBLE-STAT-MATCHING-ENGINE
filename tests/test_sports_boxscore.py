import unittest
from data.history_store import connect_history
from sports_probability.boxscore_stats import parse_minutes, persist_stats


class TestSportsBoxscore(unittest.TestCase):
    def setUp(self):
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        ("1","e1",2027,"REGULAR","2026-12-01",
                         "2026-12-01T20:00:00-05:00","2","3","HOME",1,
                         "ESPN_BOXSCORE"))
        self.db.commit()
        self.row = ("1","e1",20,10,3,1800,1)

    def test_minutes(self):
        self.assertEqual(parse_minutes("30"),1800)
        self.assertEqual(parse_minutes("30:15"),1815)
        self.assertIsNone(parse_minutes("--"))
        with self.assertRaises(ValueError):
            parse_minutes("30:99")

    def test_idempotent(self):
        persist_stats(self.db,[self.row])
        persist_stats(self.db,[self.row])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM sports_game_stats").fetchone()[0],1)

    def test_missing_game(self):
        with self.assertRaises(ValueError):
            persist_stats(self.db,[("1","unknown",20,10,3,None,None)])

    def test_dd_mismatch(self):
        with self.assertRaises(ValueError):
            persist_stats(self.db,[("1","e1",20,2,3,None,None)])

    def test_conflict(self):
        persist_stats(self.db,[self.row])
        with self.assertRaises(ValueError):
            persist_stats(self.db,[("1","e1",21,10,3,1800,1)])
        self.assertEqual(self.db.execute("SELECT pts FROM sports_game_stats").fetchone()[0],20)
