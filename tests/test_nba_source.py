
import unittest
from unittest.mock import patch
import pandas as pd

from data.nba_source import fetch_player_dd_data


class TestNBAPlayerGameHistory(unittest.TestCase):

    @patch("data.nba_source.time.sleep")
    @patch("data.nba_source.fetch_season_logs")
    def test_game_and_dd_counters(
        self,
        mock_logs,
        mock_sleep
    ):
        mock_logs.return_value = pd.DataFrame([
            {
                "GAME_ID": "001",
                "GAME_DATE": "Dec 20, 2026",
                "MATCHUP": "UTA vs. HOU",
                "DD2": 1,
            },
            {
                "GAME_ID": "002",
                "GAME_DATE": "Dec 22, 2026",
                "MATCHUP": "UTA @ HOU",
                "DD2": 0,
            },
            {
                "GAME_ID": "003",
                "GAME_DATE": "Dec 24, 2026",
                "MATCHUP": "UTA vs. LAL",
                "DD2": 1,
            },
        ])

        result = fetch_player_dd_data(
            player_id=123,
            debut_date="2026-10-20",
            as_of_date="2026-12-29",
            next_opponent="HOU",
        )

        self.assertEqual(result["career_games"], 3)
        self.assertEqual(result["career_dd"], 2)

        self.assertEqual(result["home_games"], 2)
        self.assertEqual(result["away_games"], 1)

        self.assertEqual(result["home_dd"], 2)
        self.assertEqual(result["away_dd"], 0)

        self.assertEqual(result["opponent_games"], 2)
        self.assertEqual(result["opponent_dd"], 1)

        self.assertEqual(len(result["game_history"]), 3)
        self.assertEqual(len(result["dd_history"]), 2)


if __name__ == "__main__":
    unittest.main()
