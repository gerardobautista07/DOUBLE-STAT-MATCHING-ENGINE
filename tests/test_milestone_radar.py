import unittest
from engine.milestone_radar import scan_milestones


class MilestoneRadarTests(unittest.TestCase):
    def projection(self, games=665, dd=117):
        return {
            "coverage_status": "COUNT_RECONCILED",
            "applies": True,
            "scope": {"seasons": [2027]},
            "current": {"games": games, "dd": dd},
            "outcomes": {
                "PLAYS_DD": {"games": games+1, "dd": dd+1},
                "PLAYS_NO_DD": {"games": games+1, "dd": dd},
                "DNP": {"games": games, "dd": dd},
            },
        }

    def test_symbolic_and_dd(self):
        rows = scan_milestones(self.projection())
        self.assertTrue(any(r["counter"] == "games" and r["value"] == 666
                            and r["expression"] == "Revelation 13:18" for r in rows))
        self.assertTrue(any(r["counter"] == "dd" and r["value"] == 118
                            and r["cipher"] == "Ordinal" for r in rows))

    def test_prime_rank(self):
        rows = scan_milestones(self.projection(games=646))
        self.assertTrue(any(r["counter"] == "games" and r["operation"] == "PRIME_INDEX"
                            and r["value"] == 118 for r in rows))

    def test_unreconciled_rejected(self):
        p = self.projection()
        p["coverage_status"] = "PENDING_COVERAGE"
        with self.assertRaises(ValueError):
            scan_milestones(p)

    def test_nonapplicable_scope(self):
        p = self.projection()
        p["applies"] = False
        self.assertEqual(scan_milestones(p), [])
