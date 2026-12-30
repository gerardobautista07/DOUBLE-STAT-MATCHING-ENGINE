
import unittest

from data.nba_teams import NBA_TEAMS, validate_team_catalog


class TestNBATeamCatalog(unittest.TestCase):

    def test_exactly_30_teams(self):
        self.assertEqual(len(NBA_TEAMS), 30)

    def test_unique_abbreviations(self):
        abbreviations = [
            team["abbreviation"] for team in NBA_TEAMS
        ]
        self.assertEqual(len(abbreviations), len(set(abbreviations)))

    def test_catalog_validation(self):
        self.assertTrue(validate_team_catalog())

    def test_team_fields(self):
        required = {
            "name",
            "city",
            "nickname",
            "abbreviation",
            "aliases",
        }

        for team in NBA_TEAMS:
            self.assertTrue(required.issubset(team.keys()))


if __name__ == "__main__":
    unittest.main()
