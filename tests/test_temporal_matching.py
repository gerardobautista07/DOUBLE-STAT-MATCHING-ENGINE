import unittest
from datetime import date, timedelta
from engine.temporal_matching import temporal_matches


class TemporalMatchingTests(unittest.TestCase):
    def test_birthday_month_day(self):
        rows = temporal_matches("2026-01-01", birth_date="2000-05-07")
        self.assertTrue(any(r["temporal_role"] == "until_birthday"
                            and r["operation"] == "CONCAT_total_months_remaining_days"
                            and r["value"] == 46 and r["cipher"] == "Reduction"
                            for r in rows))

    def test_last_dd_days(self):
        reference = date(2026, 12, 30)
        rows = temporal_matches(reference.isoformat(),
            last_dd_date=(reference-timedelta(days=538)).isoformat())
        self.assertTrue(any(r["temporal_role"] == "since_last_dd"
                            and r["operation"] == "total_days"
                            and r["value"] == 538 and r["cipher"] == "Satanic"
                            for r in rows))

    def test_future_event_rejected(self):
        with self.assertRaises(ValueError):
            temporal_matches("2026-12-30", last_dd_date="2026-12-31")

    def test_missing_dates_not_invented(self):
        rows = temporal_matches("2026-12-30")
        self.assertTrue(all(r["temporal_role"] == "game_date" for r in rows))
