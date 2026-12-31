import unittest
from engine.decoder import decode_game


class DecoderTests(unittest.TestCase):
    def test_integrated_chain(self):
        projection = {
            "coverage_status": "COUNT_RECONCILED",
            "scope": {"seasons": [2027]},
            "applies": True,
            "current": {"games": 646, "dd": 117},
            "outcomes": {
                "PLAYS_DD": {"games": 647, "dd": 118},
                "PLAYS_NO_DD": {"games": 647, "dd": 117},
                "DNP": {"games": 646, "dd": 117},
            },
        }
        result = decode_game(player_id="fixture", game_date="2027-01-01",
            context={"player": "Test Player", "opponent": "Boston Celtics"},
            projections=[projection], birth_date="2000-05-07")
        self.assertTrue(any(g["expression"] == "DOUBLE DOUBLE"
                            and {46, 118}.issubset(g["values"])
                            and g["cross_domain"]
                            for g in result["expression_chains"]))
        self.assertTrue(any(g["value"] == 118 and g["distinct_origins"] >= 2
                            for g in result["shared_value_convergences"]))

    def test_pending_scope_is_not_projected(self):
        result = decode_game(player_id="fixture", game_date="2027-01-01",
            context={"player": "Test Player"},
            projections=[{"coverage_status": "INDEXED_PARTIAL", "scope": "career"}])
        self.assertEqual(result["milestone_evidence"], [])
        self.assertEqual(len(result["pending_scopes"]), 1)

    def test_missing_identity_rejected(self):
        with self.assertRaises(ValueError):
            decode_game(player_id="", game_date="2027-01-01",
                        context={}, projections=[])
