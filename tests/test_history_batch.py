import unittest
from data.history_batch import collect_day, persist_observations, parse_boxscore, event_context
from data.history_store import connect_history, save_inventory
from data.history_queries import query_dd, HistoryCoverageError


class DailyBatchTests(unittest.TestCase):
    def setUp(self):
        self.event = {"id":"game", "date":"2026-12-30T00:00:00Z",
                      "season":{"year":2027,"type":2}, "competitions":[{
                       "id":"game", "date":"2026-12-30T00:00:00Z",
                       "status":{"type":{"completed":True,"name":"STATUS_FINAL"}},
                       "competitors":[{"homeAway":"home","team":{"id":"1"}},
                                      {"homeAway":"away","team":{"id":"2"}}]}]}
        self.summary = {"header":self.event, "boxscore":{"players":[
            {"team":{"id":"1"},"statistics":[{"labels":["PTS","REB","AST"],"athletes":[
                {"athlete":{"id":"a"},"stats":["10","11","12"]},
                {"athlete":{"id":"retired"},"stats":["10","11","12"]}]}]},
            {"team":{"id":"2"},"statistics":[{"labels":["PTS","REB","AST"],"athletes":[
                {"athlete":{"id":"b"},"stats":["4","3","5"]},
                {"athlete":{"id":"c"},"didNotPlay":True,"stats":[]}]}]}]}}
        self.active = {"a","b","c","unseen"}
        self.db = connect_history(":memory:")
        self.addCleanup(self.db.close)
        save_inventory(self.db,"2026-12-30",[
            {"espn_player_id":aid,"full_name":aid,"identity_status":"ESPN_ONLY"}
            for aid in self.active])

    def fetch(self, endpoint, params):
        return {"events":[self.event]} if endpoint == "scoreboard" else self.summary

    def test_day_deduplicated_and_all_active_participants(self):
        called=[]
        def fetch(endpoint,params):
            called.append(endpoint)
            return self.fetch(endpoint,params)
        rows, report=collect_day("2026-12-29",fetch,self.active)
        self.assertEqual(called.count("summary"),1)
        self.assertEqual(report["rows"],2)
        self.assertEqual(report["explicit_dnp_ids"],["c"])
        self.assertEqual(report["played_ids"],["a","b"])
        self.assertEqual([r["dd"] for r in rows],[1,0])
        self.assertEqual(rows[1]["location"],"AWAY")

    def test_incomplete_game_not_accepted(self):
        self.summary["boxscore"]["players"][1]["statistics"][0]["athletes"][0]["stats"]=[]
        rows, report=collect_day("2026-12-29",self.fetch,self.active)
        self.assertEqual(rows,[])
        self.assertEqual(report["successful"],0)
        self.assertEqual(len(report["errors"]),1)

    def test_duplicate_athlete_rejected(self):
        athletes=self.summary["boxscore"]["players"][0]["statistics"][0]["athletes"]
        athletes.append(athletes[0])
        with self.assertRaises(ValueError):
            parse_boxscore(self.summary,event_context(self.event),self.active)

    def test_persist_and_resume_without_certifying(self):
        rows,_=collect_day("2026-12-29",self.fetch,self.active)
        persist_observations(self.db,rows,"2026-12-29")
        persist_observations(self.db,rows,"2026-12-29")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],2)
        with self.assertRaises(HistoryCoverageError):
            query_dd(self.db,"a",[2027],["REGULAR"],"2026-12-29")
        rows[0]["dd"]=0
        with self.assertRaises(ValueError):
            persist_observations(self.db,rows,"2026-12-29")

    def test_play_in_excluded(self):
        self.event["competitions"][0]["notes"]=[{"headline":"Play-In"}]
        self.assertIsNone(event_context(self.event))

    def test_two_definitions_one_box(self):
        from sports_probability.boxscore_stats import persist_stats
        from data.sports_inputs import prepare
        group=self.summary["boxscore"]["players"][0]["statistics"][0]
        group["labels"] += ["STL","BLK"]
        group["athletes"][0]["stats"]=["10","2","1","10","0"]
        stats=[]
        rows,report=collect_day("2026-12-29",self.fetch,self.active,stats)
        self.assertEqual(report["sports_errors"],[])
        self.assertEqual(len(stats),2)
        persist_observations(self.db,rows,"2026-12-29")
        persist_stats(self.db,stats,observations=rows)
        prepare(self.db)
        self.assertEqual(tuple(self.db.execute("""SELECT g.dd,s.dd FROM effective_player_games g
            JOIN sports_dd s USING(espn_player_id,event_id) WHERE g.espn_player_id='a'""").fetchone()),(1,0))

    def test_final_dnp_separate(self):
        from data.prospective import schema,explicit_results,followup
        from unittest.mock import patch
        from datetime import datetime
        from data.prospective import EAST
        import json
        schema(self.db)
        record=json.dumps(dict(team="2",opponent="1",grade=None,sports={"probability":.3}))
        self.db.execute("INSERT INTO frozen_dd VALUES ('c','game','2026-12-29','2026-12-28T16:00:00-05:00',?)",(record,))
        with patch("data.prospective.datetime") as clock:
            clock.now.return_value=datetime(2026,12,30,tzinfo=EAST)
            self.assertEqual(explicit_results(self.db,lambda url:self.summary),{})
        self.assertEqual(followup(self.db)["dnp"],1)
        self.assertEqual(followup(self.db)["scored"],0)
