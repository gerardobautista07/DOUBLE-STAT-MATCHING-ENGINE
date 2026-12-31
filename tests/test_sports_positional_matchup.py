import unittest
from datetime import date
from sports_probability.positional_matchup import profiles


def row(day, game, player, weights, pts=12, reb=11, ast=10):
    return dict(date=date.fromisoformat(day), game_id=game,
                player_id=player, opponent="BOS", position_weights=weights,
                pts=pts, reb=reb, ast=ast)


class TestPositionalMatchup(unittest.TestCase):
    def test_temporal_and_hybrid(self):
        rows=[row("2026-01-01","1","a",{"PG":.5,"SG":.5}),
              row("2026-01-01","1","b",{"C":1}),
              row("2026-01-02","2","a",{"PG":1})]
        a,b,c=list(profiles(rows))
        self.assertIsNone(a["profiles"]["PG"]["rates"])
        self.assertIsNone(b["profiles"]["PG"]["rates"])
        self.assertEqual(c["profiles"]["PG"]["exposure"],.5)
        self.assertEqual(c["profiles"]["PG"]["rates"],[12,11,10,1,1,1,1])
        self.assertIsNone(c["profiles"]["PF"]["rates"])

    def test_unknown_position(self):
        a,b=list(profiles([row("2026-01-01","1","a",None),
                           row("2026-01-02","2","a",{"SF":1})]))
        self.assertEqual(a["position_weights"],{})
        self.assertIsNone(b["profiles"]["SF"]["rates"])

    def test_invalid_weights(self):
        with self.assertRaises(ValueError):
            list(profiles([row("2026-01-01","1","a",{"PG":.4})]))

    def test_duplicate(self):
        r=row("2026-01-01","1","a",{"PF":1})
        with self.assertRaises(ValueError):
            list(profiles([r,r]))

    def test_window(self):
        rows=[row("2026-01-01","1","a",{"C":1}),
              row("2026-01-02","2","a",{"C":1},2,3,4),
              row("2026-01-03","3","a",{"C":1})]
        last=list(profiles(rows,window=1))[-1]
        self.assertEqual(last["profiles"]["C"]["rates"],[2,3,4,0,0,0,0])
