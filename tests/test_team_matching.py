import unittest

from engine.team_matching import (
    build_team_gematria_catalog,
    find_team_gematria_matches,
)


class TestTeamMatching(unittest.TestCase):

    def test_catalog_is_generated(self):
        catalog = build_team_gematria_catalog()
        self.assertGreater(len(catalog), 0)

    def test_all_teams_are_included(self):
        catalog = build_team_gematria_catalog()
        teams = {item["team"] for item in catalog}
        self.assertEqual(len(teams), 30)

    def test_team_double_double_combinations(self):
        catalog = build_team_gematria_catalog()

        self.assertTrue(any(
            item["expression"] == "Boston Celtics DOUBLE DOUBLE"
            for item in catalog
        ))

    def test_matches_are_generated(self):
        matches = find_team_gematria_matches()

        self.assertIsInstance(matches, list)

        for match in matches:
            self.assertIn("cipher", match)
            self.assertIn("value", match)
            self.assertGreaterEqual(len(match["matches"]), 2)


if __name__ == "__main__":
    unittest.main()
