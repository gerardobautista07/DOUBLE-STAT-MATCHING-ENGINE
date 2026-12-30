import unittest
from data.history_profiles import (init_profiles,parse_rosters,birth_date,season_options,
    discover_player,pending_players,pending_seasons,save_profiles)
from data.history_store import connect_history,save_inventory


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.db=connect_history(":memory:")
        self.addCleanup(self.db.close)
        init_profiles(self.db)
        self.inventory=[{"espn_player_id":"a","full_name":"Test Player Jr.","identity_status":"ESPN_ONLY"},
                        {"espn_player_id":"b","full_name":"Other Player","identity_status":"ESPN_ONLY"},
                        {"nba_player_id":123,"espn_player_id":None,"full_name":"NBA Only","identity_status":"NBA_ONLY"}]
        save_inventory(self.db,"2026-12-30",self.inventory)
        self.cutoff="2026-12-29"
        self.filters={"filters":[{"name":"season","options":[
            {"value":"2027","displayValue":"2026-27"},{"value":"2026","displayValue":"2025-26"},
            {"value":"2024","displayValue":"2023-24"}]}]}

    def test_civil_date_preserved(self):
        self.assertEqual(birth_date("2000-01-15T00:00:00Z","2026-12-30"),"2000-01-15")
        with self.assertRaises(ValueError):
            birth_date("2026-12-31","2026-12-30")

    def test_roster_active_only_and_name_match(self):
        rows,issues=parse_rosters([("1",{"athletes":[
            {"id":"a","fullName":"Test Player","dateOfBirth":"2000-01-15T00:00Z"},
            {"id":"b","fullName":"Different Name","dateOfBirth":"2001-01-02"},
            {"id":"retired","fullName":"Retired","dateOfBirth":"1980-01-01"}]})],self.inventory,"2026-12-30")
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["name_status"],"ESPN_NAME_MATCH")
        self.assertEqual(rows[1]["name_status"],"NAME_REVIEW")
        save_profiles(self.db,rows)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM player_profile_observation").fetchone()[0],2)

    def test_duplicate_id_is_not_overwritten(self):
        with self.assertRaises(ValueError):
            parse_rosters([("1",{"athletes":[{"id":"a","fullName":"Test Player"}]}),
                           ("2",{"athletes":[{"id":"a","fullName":"Test Player"}]})],self.inventory,"2026-12-30")

    def test_season_options_do_not_fill_gap(self):
        self.assertEqual(season_options(self.filters,2027),[2024,2026,2027])

    def test_conflicting_label_fails(self):
        self.filters["filters"][0]["options"][0]["displayValue"]="2020-21"
        with self.assertRaises(ValueError):
            season_options(self.filters,2027)

    def test_filters_only_not_zero_games(self):
        result=discover_player(self.db,"a",2027,self.cutoff,lambda a,y:self.filters)
        self.assertEqual(result["status"],"OPTIONS_FOUND")
        self.assertTrue(result["filter_only_response"])
        self.assertEqual(result["index_status"],"UNVERIFIED")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],0)
        self.assertEqual(pending_seasons(self.db,self.cutoff,2027,10),[("a",2024),("a",2026)])
        self.assertEqual(pending_players(self.db,self.cutoff,2027,10),["b"])

    def test_unknown_option_stays_unverified(self):
        result=discover_player(self.db,"a",2027,self.cutoff,lambda a,y:{"filters":[]})
        self.assertEqual(result["status"],"SOURCE_ERROR")
        self.assertEqual(pending_players(self.db,self.cutoff,2027,10),["b","a"])
