import unittest
from engine.integrated import combine


def fixture():
    p = dict(
        player_id="1",
        full_name="Test Player",
        team="BOS",
        opponent="CLE",
        coverage="CERTIFIED",
        cutoff="2026-12-20",
        identity_status="VERIFIED",
        birth_date=None,
        debut_date=None,
        next_game=dict(
            game_date="2026-12-21",
            arena="Fixture Arena",
            location="HOME",
            season_type="REGULAR",
        ),
        observed={
            "total / carrera": dict(
                games=20, dd=10, last_dd="2026-12-20", next_dd=11, next_game=21
            )
        },
    )
    rows = [
        (
            str(i),
            f"2026-12-{i:02}",
            12,
            11 if i % 2 == 0 else 0,
            10 if i % 2 == 0 else 0,
            int(i % 2 == 0),
            "fixture",
        )
        for i in range(1, 22)
    ]
    return p, rows


class Integrated(unittest.TestCase):
    def test_cutoff_and_independence(self):
        p, h = fixture()
        r = combine(p, h)
        self.assertIn("catalog", r["analysis"])
        self.assertEqual(r["sports"]["probability"], 0.5)
        self.assertEqual(r["sports"]["dd"], 10)
        p.update(availability="OUT", verified_aliases=["Example"])
        updated = combine(p, h[:-1])
        self.assertIn("OUT", updated["warnings"])
        self.assertEqual(updated["sports"]["probability"], 0.5)
        self.assertIsNone(updated["sports"]["participation_probability"])
        self.assertIn("player_alias_0", updated["analysis"]["catalog"])

    def test_pending(self):
        p, h = fixture()
        self.assertIsNone(combine(p, h[1:])["sports"]["probability"])
        p["coverage"] = "PARTIAL"
        self.assertIsNone(combine(p, h)["sports"]["probability"])
        p["next_game"] = None
        self.assertEqual(combine(p, h)["sports"]["status"], "NO_FIXTURE")
