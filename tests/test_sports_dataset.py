import unittest
from datetime import date
from unittest.mock import patch
from data.history_store import connect_history
from sports_probability.training_dataset import build_dataset, flatten, temporal_split


class TestSportsDataset(unittest.TestCase):
    def test_flatten(self):
        self.assertEqual(flatten({"a":{"b":2,"c":None},"flag":False}),
                         {"a_b":2,"a_c":None})

    def test_split(self):
        examples = [{"game_date":d} for d in ("2026-01-01","2026-02-01","2026-03-01")]
        result = temporal_split(examples,validation_start=date(2026,2,1),test_start=date(2026,3,1))
        self.assertEqual([len(result[k]) for k in ("train","validation","test")],[1,1,1])

    def test_strict_exclusion(self):
        db = connect_history(":memory:")
        self.addCleanup(db.close)
        db.execute("INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   ("1","e1",2027,"REGULAR","2026-12-01",
                    "2026-12-01T20:00:00-05:00","2","3","HOME",1,"ESPN_BOXSCORE"))
        with patch("sports_probability.training_dataset.advanced_features",return_value={"advanced":None}) as features:
            result = build_dataset(db,start=date(2026,12,1),end=date(2026,12,1))
        self.assertEqual(result["targets"],1)
        self.assertEqual(result["examples"],[])
        self.assertEqual(result["excluded"]["unverified_or_insufficient_history"],1)
        self.assertEqual(features.call_args.kwargs["target_date"],date(2026,12,1))
