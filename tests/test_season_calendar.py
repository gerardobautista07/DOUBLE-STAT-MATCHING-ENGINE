import unittest
from data.season_calendar import in_season
from data.history_index import parse_index, init_index, store_index, hydrate_pending_events
from data.history_batch import event_context
from data.history_store import connect_history, save_inventory


class SeasonCalendarTests(unittest.TestCase):
    def test_explicit_exception(self):
        self.assertTrue(in_season("2020-10-11",2020,"PLAYOFFS"))
        self.assertFalse(in_season("2020-10-12",2020,"PLAYOFFS"))
        self.assertFalse(in_season("2020-10-11",2020,"REGULAR"))
        self.assertFalse(in_season("2019-10-11",2019,"PLAYOFFS"))

    def test_index_boxscore_and_database_agree(self):
        stamp = "2020-10-12T00:00:00Z"
        payload = {"labels":["PTS","REB","AST"],
                   "events":{"final":{"gameDate":stamp,"atVs":"vs","opponent":{"id":"2"}}},
                   "seasonTypes":[{"displayName":"2019-20 Playoffs","categories":[{"events":[
                       {"eventId":"final","stats":["10","10","2"]}]}]}]}
        rows, skipped = parse_index(payload,2020,"2020-10-11")
        self.assertEqual(rows[0]["game_date"],"2020-10-11")
        self.assertEqual(parse_index(payload,2020,"2020-10-10")[0],[])
        header = {"id":"final","season":{"year":2020,"type":3},"competitions":[{
            "id":"final","date":stamp,"status":{"type":{"completed":True,"name":"STATUS_FINAL"}},
            "competitors":[{"team":{"id":"1"},"homeAway":"home"},{"team":{"id":"2"},"homeAway":"away"}]}]}
        self.assertEqual(event_context(header)["game_date"],"2020-10-11")
        summary = {"header":header,"boxscore":{"players":[
            {"team":{"id":"1"},"statistics":[{"labels":["PTS","REB","AST"],
              "athletes":[{"athlete":{"id":"a"},"stats":["10","10","2"]}]}]},
            {"team":{"id":"2"},"statistics":[{"labels":["PTS","REB","AST"],
              "athletes":[{"athlete":{"id":"retired"},"stats":["1","2","3"]}]}]}]}}
        db=connect_history(":memory:")
        self.addCleanup(db.close)
        init_index(db)
        save_inventory(db,"2020-10-12",[
            {"espn_player_id":"a","full_name":"A","identity_status":"ESPN_ONLY"}])
        store_index(db,"a",2020,"2020-10-11",rows,skipped)
        fetch=lambda endpoint,params:summary
        self.assertEqual(hydrate_pending_events(db,2020,"2020-10-11",fetch,5,"2020-10-12"),[])
        report=hydrate_pending_events(db,2020,"2020-10-11",fetch,5,"2020-10-01")
        self.assertEqual(report[0]["status"],"OBSERVED")
        self.assertEqual(report[0]["inserted"],1)
        self.assertEqual(tuple(db.execute("SELECT season_end,season_type,game_date,dd FROM player_games").fetchone()),
                         (2020,"PLAYOFFS","2020-10-11",1))
        header["competitions"][0]["date"]="2020-10-13T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"fuera de temporada"):
            event_context(header)
