
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import pandas as pd

from data.nba_source import (
    NBADataSourceError,
    fetch_player_bio,
    fetch_player_complete_data,
    fetch_player_dd_data,
)


class TestNBAPlayerGameHistory(unittest.TestCase):

    @patch("data.nba_source.time.sleep")
    @patch("data.nba_source.fetch_season_logs")
    def test_game_and_dd_counters(
        self,
        mock_logs,
        mock_sleep,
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

        self.assertEqual(
            result["first_dd_date"],
            "2026-12-20",
        )

        self.assertEqual(
            result["last_dd_date"],
            "2026-12-24",
        )

        self.assertEqual(
            result["games_by_season_type"]["Regular Season"],
            3,
        )

    @patch("data.nba_source.commonplayerinfo.CommonPlayerInfo")
    def test_player_bio_is_loaded(self, mock_player_info):

        mock_player_info.return_value = SimpleNamespace(
            common_player_info=pd.DataFrame([
                {
                    "PERSON_ID": 123,
                    "DISPLAY_FIRST_LAST": "Test Player",
                    "BIRTHDATE": "2000-01-15T00:00:00",
                    "FROM_YEAR": "2020",
                }
            ])
        )

        result = fetch_player_bio(123)

        self.assertEqual(result["player_id"], 123)
        self.assertEqual(result["player_name"], "Test Player")
        self.assertEqual(result["full_name"], "Test Player")
        self.assertEqual(result["birth_date"], "2000-01-15")
        self.assertEqual(result["first_season_year"], 2020)

    @patch("data.nba_source.commonplayerinfo.CommonPlayerInfo")
    def test_player_bio_rejects_wrong_id(self, mock_player_info):

        mock_player_info.return_value = SimpleNamespace(
            common_player_info=pd.DataFrame([
                {
                    "PERSON_ID": 999,
                    "DISPLAY_FIRST_LAST": "Other Player",
                    "BIRTHDATE": "2000-01-15",
                    "FROM_YEAR": "2020",
                }
            ])
        )

        with self.assertRaises(NBADataSourceError):
            fetch_player_bio(123)

    @patch("data.nba_source.fetch_player_dd_data")
    @patch("data.nba_source.fetch_player_bio")
    def test_complete_data_uses_first_game_as_debut(
        self,
        mock_bio,
        mock_history,
    ):
        mock_bio.return_value = {
            "player_id": 123,
            "player_name": "Test Player",
            "full_name": "Test Player",
            "birth_date": "2000-01-15",
            "first_season_year": 2020,
            "bio_source": "NBA Stats CommonPlayerInfo",
        }

        mock_history.return_value = {
            "player_id": 123,
            "as_of_date": "2026-12-29",
            "debut_date": "2020-10-01",
            "career_games": 2,
            "career_dd": 1,
            "game_history": [
                {
                    "game_id": "002",
                    "game_date": "2020-12-25",
                    "dd": 0,
                },
                {
                    "game_id": "001",
                    "game_date": "2020-12-22",
                    "dd": 1,
                },
            ],
            "dd_history": [
                {
                    "game_id": "001",
                    "game_date": "2020-12-22",
                    "dd": 1,
                }
            ],
        }

        result = fetch_player_complete_data(
            player_id=123,
            as_of_date="2026-12-29",
        )

        self.assertEqual(
            result["birth_date"],
            "2000-01-15",
        )

        self.assertEqual(
            result["debut_date"],
            "2020-12-22",
        )

        self.assertEqual(
            result["career_games"],
            2,
        )

        self.assertEqual(
            result["career_dd"],
            1,
        )

        mock_history.assert_called_once_with(
            player_id=123,
            debut_date="2020-10-01",
            as_of_date="2026-12-29",
            next_opponent=None,
            season_type="Both",
        )

    @patch("data.nba_source.fetch_player_dd_data")
    @patch("data.nba_source.fetch_player_bio")
    def test_complete_data_rejects_empty_history(
        self,
        mock_bio,
        mock_history,
    ):
        mock_bio.return_value = {
            "player_id": 123,
            "player_name": "Test Player",
            "full_name": "Test Player",
            "birth_date": "2000-01-15",
            "first_season_year": 2020,
            "bio_source": "NBA Stats CommonPlayerInfo",
        }

        mock_history.return_value = {
            "player_id": 123,
            "game_history": [],
            "dd_history": [],
        }

        with self.assertRaises(NBADataSourceError):
            fetch_player_complete_data(
                player_id=123,
                as_of_date="2026-12-29",
            )


if __name__ == "__main__":
    unittest.main()
