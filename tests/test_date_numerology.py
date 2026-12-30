import unittest
from datetime import date
from engine.dates import date_numerology,calendar_interval,birthday_context,completed_years

class DateNumerologyTests(unittest.TestCase):
    def test_user_example(self):
        result=date_numerology("2026-12-29")
        self.assertEqual([row["value"] for row in result["values"]],[87,51,24,67,22,6])
        self.assertEqual((result["day_of_year"],result["days_left_in_year"]),(363,2))
    def test_month_and_day_not_approximation(self):
        result=calendar_interval(date(2026,4,21),date(2026,12,30))
        self.assertEqual((result["total_months"],result["remaining_days"]),(8,9))
    def test_month_end_clamp(self):
        result=calendar_interval(date(2024,1,31),date(2024,2,29))
        self.assertEqual((result["total_months"],result["remaining_days"]),(1,0))
    def test_leap_birthday_consistent(self):
        result=birthday_context("2000-02-29","2026-02-28")
        self.assertEqual(result["last_birthday"],"2026-02-28")
        self.assertEqual(result["since_birthday"]["total_days"],0)
        self.assertEqual(completed_years(date(2000,2,29),date(2026,2,28)),26)
    def test_future_birth_rejected(self):
        with self.assertRaises(ValueError):
            birthday_context("2027-01-01","2026-12-29")

    def test_profile_report_preserves_missing_debut_and_identity(self):
        from data.history_profiles import init_profiles,save_profiles
        from data.profile_dates import build_date_report
        from data.history_store import connect_history,save_inventory
        db=connect_history(":memory:")
        self.addCleanup(db.close)
        init_profiles(db)
        save_inventory(db,"2026-12-30",[
            {"espn_player_id":"x","full_name":"Test","identity_status":"ESPN_ONLY"},
            {"nba_player_id":3,"full_name":"Pending","identity_status":"NBA_ONLY"}])
        save_profiles(db,[{"espn_player_id":"x","snapshot_date":"2026-12-30","full_name":"Test",
            "birth_date":"2000-10-10","roster_team_id":"1","source_url":"fixture","name_status":"ESPN_NAME_MATCH"}])
        report=build_date_report(db,"2026-12-30")
        self.assertEqual((report["inventory"],report["birthdays"],report["verified_debuts"]),(2,1,0))
        with self.assertRaises(ValueError):
            build_date_report(db,"2026-12-29")
