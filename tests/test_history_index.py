import unittest
from data.history_index import init_index,parse_index,store_index,select_pending,hydrate_index
from data.history_store import connect_history,save_inventory,store_season
from data.history_queries import query_dd,HistoryCoverageError


class HistoryIndexTests(unittest.TestCase):
    def setUp(self):
        self.db=connect_history(":memory:")
        self.addCleanup(self.db.close)
        init_index(self.db)
        save_inventory(self.db,"2026-12-30",[
            {"espn_player_id":"a","full_name":"A","identity_status":"ESPN_ONLY"},
            {"espn_player_id":"b","full_name":"B","identity_status":"ESPN_ONLY"},
            {"nba_player_id":1,"full_name":"C","identity_status":"NBA_ONLY"}])
        self.cutoff="2026-12-29"
        self.payload={"labels":["PTS","REB","AST"],"events":{
            "game":{"gameDate":"2026-12-30T00:00:00Z","atVs":"vs","opponent":{"id":"2"}},
            "no":{"gameDate":"2026-12-28T00:00:00Z","atVs":"@","opponent":{"id":"3"}}},
            "seasonTypes":[{"displayName":"2026-27 Regular Season","categories":[{"events":[
                {"eventId":"game","stats":["10","10","10"]},
                {"eventId":"no","stats":["3","2","1"]}]}]}]}
        self.summary={"header":{"id":"game","season":{"year":2027,"type":2},
             "competitions":[{"id":"game","date":"2026-12-30T00:00:00Z",
             "status":{"type":{"completed":True,"name":"STATUS_FINAL"}},
             "competitors":[{"team":{"id":"1"},"homeAway":"home"},{"team":{"id":"2"},"homeAway":"away"}]}]},
            "boxscore":{"players":[{"team":{"id":"1"},"statistics":[{"labels":["PTS","REB","AST"],
                "athletes":[{"athlete":{"id":"a"},"stats":["10","10","10"]}]}]},
                {"team":{"id":"2"},"statistics":[{"labels":["PTS","REB","AST"],
                "athletes":[{"athlete":{"id":"retired"},"stats":["3","2","1"]}]}]}]}}
    def index(self):
        rows,skipped=parse_index(self.payload,2027,self.cutoff)
        return store_index(self.db,"a",2027,self.cutoff,rows,skipped)
    def test_parse_dd_timezone_and_non_dd(self):
        rows,_=parse_index(self.payload,2027,self.cutoff)
        self.assertEqual([(r["game_date"],r["dd"]) for r in rows],[("2026-12-27",0),("2026-12-29",1)])
    def test_wrong_season_rejected(self):
        with self.assertRaises(ValueError):
            parse_index(self.payload,2026,self.cutoff)
    def test_invalid_and_duplicate_rejected(self):
        entries=self.payload["seasonTypes"][0]["categories"][0]["events"]
        entries.append(entries[0])
        with self.assertRaises(ValueError):
            parse_index(self.payload,2027,self.cutoff)
    def test_index_is_not_game_history(self):
        result=self.index()
        self.assertEqual(result["indexed_games"],2)
        self.assertEqual(result["status"],"INDEXED_PARTIAL")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],0)
        self.assertEqual(select_pending(self.db,2027,self.cutoff,5),["b"])
    def test_hydrate_matching_boxscore_only(self):
        self.index()
        result=hydrate_index(self.db,"a",2027,self.cutoff,lambda endpoint,params:self.summary,5)
        self.assertEqual((result["inserted"],result["matched"]),(1,1))
        self.assertEqual(len(result["errors"]),1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],1)
        with self.assertRaises(HistoryCoverageError):
            query_dd(self.db,"a",[2027],["REGULAR"],self.cutoff)
    def test_dd_disagreement_does_not_insert(self):
        self.index()
        self.summary["boxscore"]["players"][0]["statistics"][0]["athletes"][0]["stats"]=["2","3","4"]
        result=hydrate_index(self.db,"a",2027,self.cutoff,lambda endpoint,params:self.summary,5)
        self.assertEqual(result["inserted"],0)
    def test_observed_absent_from_index_reported(self):
        store_season(self.db,"a",2027,"REGULAR",self.cutoff,[{
            "espn_player_id":"a","event_id":"extra","season_end":2027,"season_type":"REGULAR",
            "game_date":"2026-12-28","game_timestamp":"2026-12-28T19:00:00-05:00",
            "team_id":"1","opponent_id":"2","location":"HOME","dd":0,"source":"ESPN_BOXSCORE"}])
        report=self.index()
        self.assertEqual(report["status"],"DISCREPANCY")
        self.assertEqual(report["missing_from_index"],["extra"])
    def test_empty_is_not_zero(self):
        rows,skipped=parse_index({"events":{},"seasonTypes":[]},2027,self.cutoff)
        self.assertEqual(store_index(self.db,"b",2027,self.cutoff,rows,skipped)["status"],"EMPTY_UNVERIFIED")

    def test_unique_event_backfills_all_active_participants(self):
        from data.history_index import hydrate_pending_events
        self.index()
        self.summary["boxscore"]["players"][1]["statistics"][0]["athletes"].append(
            {"athlete":{"id":"b"},"stats":["5","3","2"]})
        calls=[]
        def fetch(endpoint,params):
            calls.append(params["event"])
            return self.summary
        result=hydrate_pending_events(self.db,2027,self.cutoff,fetch,2)
        self.assertEqual(len(calls),2)
        self.assertEqual(sum(r["inserted"] for r in result),2)
        observed=self.db.execute("SELECT espn_player_id,dd FROM player_games ORDER BY espn_player_id").fetchall()
        self.assertEqual([tuple(r) for r in observed],[("a",1),("b",0)])
        self.assertEqual(sum(r["status"]=="OBSERVED" for r in result),1)
        calls.clear()
        hydrate_pending_events(self.db,2027,self.cutoff,fetch,2)
        self.assertEqual(calls,["no"])


    def test_global_historical_queue(self):
        self.index()
        historical={**self.payload,"events":{"old":{"gameDate":"2020-10-11",
                    "atVs":"vs","opponent":{"id":"2"}}},
                    "seasonTypes":[{"displayName":"2019-20 Playoffs","categories":[
                    {"events":[{"eventId":"old","stats":["10","10","0"]}]}]}]}
        rows,skipped=parse_index(historical,2020,self.cutoff)
        store_index(self.db,"a",2020,self.cutoff,rows,skipped)
        calls=[]
        def fetch(endpoint,params):
            calls.append(params["event"])
            return self.summary
        from data.history_index import hydrate_pending_events
        result=hydrate_pending_events(self.db,None,self.cutoff,fetch,2,before_season=2027)
        self.assertEqual(calls,["old"])
        self.assertEqual(result[0]["season_end"],2020)
