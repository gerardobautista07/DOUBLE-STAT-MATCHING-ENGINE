"""Datos artificiales. No corresponden a jugadores activos."""

import unittest
from engine.decoder import decode_game
from data.decoder_adapter import build_projections
from data.nba_archive import dd


def fixture(games, hits, opponent="Milwaukee", birthday=None, day="2026-01-01"):
    observed = {
        "total / HOME": dict(
            games=games, dd=hits, next_game=games + 1, next_dd=hits + 1, last_dd=None
        )
    }
    return decode_game(
        player_id="fixture",
        game_date=day,
        context={"opponent": opponent},
        birth_date=birthday,
        projections=build_projections(
            dict(coverage="CERTIFIED", observed=observed, cutoff="2025-12-31")
        ),
    )


class PhaseTwo(unittest.TestCase):
    def test_118_home(self):
        m = fixture(200, 117)["milestone_evidence"]
        self.assertTrue(
            any(
                r["scope"]["label"] == "total / HOME"
                and r["current"] == 117
                and r["milestone"] == 118
                and r["expression_role"] == "double_double"
                and r["cipher"] == "Ordinal"
                and r["operation"] == "EXACT_EQUALITY"
                for r in m
            )
        )

    def test_647_prime(self):
        m = fixture(646, 99)["milestone_evidence"]
        self.assertTrue(
            any(
                r["milestone"] == 647
                and r["value"] == 118
                and r["operation"] == "PRIME_INDEX"
                and r["expression"] == "DOUBLE DOUBLE"
                for r in m
            )
        )

    def test_symbolic_not_cipher(self):
        m = fixture(665, 40)["milestone_evidence"]
        self.assertTrue(
            any(
                r["value"] == 666
                and r["expression"] == "Revelation 13:18"
                and r["cipher"] is None
                for r in m
            )
        )

    def test_four_months_six_days(self):
        rows = fixture(665, 40, birthday="2001-05-07")["temporal_evidence"]
        self.assertTrue(
            any(
                r["temporal_role"] == "until_birthday"
                and r["operation"].startswith("CONCAT_total_months")
                and r["value"] == 46
                and r["expression_role"] == "double_double"
                for r in rows
            )
        )

    def test_anchored_convergence_and_overlap(self):
        # El día 46 en 2026 es el 15 de febrero. El rival sintético suma 46.
        result = fixture(200, 45, opponent="TZ", day="2026-02-15")
        links = [g for g in result["ranked_links"] if g["value"] == 46]
        self.assertEqual(len(links), 1)
        self.assertTrue(links[0]["primary"])
        self.assertTrue(
            {"opponent", "date", "milestone", "double_double"}
            <= set(links[0]["direct"])
        )

    def test_no_date_or_no_dd(self):
        self.assertFalse(any(g["primary"] for g in fixture(646, 0)["ranked_links"]))

    def test_partial_cannot_project(self):
        self.assertNotIn("outcomes", build_projections({"coverage": "PARTIAL"})[0])

    def test_no_missing_or_negative(self):
        with self.assertRaises(KeyError):
            dd({"points": 12})
        with self.assertRaises(ValueError):
            dd(dict(points=10, assists=10, steals=-1, blocks=0, reboundsTotal=2))


class ArchiveTests(unittest.TestCase):
    def test_replay_preserves_original_and_debut_requires_box(self):
        from unittest.mock import patch
        from data.nba_archive import audit
        from data.history_store import connect_history, save_inventory, store_season
        from data.history_sync import SCHEMA

        db = connect_history(":memory:")
        self.addCleanup(db.close)
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO dd_team VALUES (?,?)", [("1", "ATL"), ("2", "BOS")])
        save_inventory(
            db,
            "2026-12-30",
            [
                dict(
                    full_name="Fixture",
                    identity_status="VERIFIED",
                    nba_player_id=123,
                    espn_player_id="p",
                )
            ],
        )
        day = "2026-11-15"
        game = dict(
            espn_player_id="p",
            event_id="e",
            season_type="REGULAR",
            season_end=2027,
            game_date=day,
            game_timestamp=day + "T20:00:00-05:00",
            team_id="1",
            opponent_id="2",
            location="HOME",
            dd=0,
            source="ESPN_BOXSCORE",
        )
        store_season(db, "p", 2027, "REGULAR", day, [game], 1, "fixture")
        gid = "0022600001"
        row = [day, 1610612737, 1610612738, "HOME", 1]
        args = (db, day, {"123": {gid: row}}, {tuple(row[:3]): gid})
        with patch("pathlib.Path.glob", return_value=[]):
            audit(*args, download=False)
        self.assertIsNone(db.execute("SELECT debut FROM archive_check").fetchone()[0])
        from pathlib import Path
        import json

        with patch("pathlib.Path.glob", return_value=[Path(gid + ".json")]), patch(
            "pathlib.Path.read_text", return_value=json.dumps({"123": row})
        ):
            for _ in range(2):
                audit(*args, download=False)
        self.assertEqual(db.execute("SELECT dd FROM player_games").fetchone()[0], 0)
        self.assertEqual(
            tuple(
                db.execute(
                    "SELECT count(*),sum(dd) FROM effective_player_games"
                ).fetchone()
            ),
            (1, 1),
        )
        self.assertEqual(
            db.execute("SELECT debut FROM archive_check").fetchone()[0], day
        )

class ExpandedRadar(unittest.TestCase):
    def test_extra_ciphers_and_alert(self):
        for hits in (45,61):
            decoded=fixture(665,hits)
            self.assertEqual(len(decoded["alerts_666"]),1)
            self.assertTrue(any(row["value"]==hits+1 and row["counter"]=="dd"
                                and row["expression_role"]=="double_double" and not row["path"]
                                for row in decoded["milestone_evidence"]))

    def test_exact_inverse(self):
        from engine.numbers import numeric_relations
        for n,operation,value in ((81,"SQUARE_ROOT",9),(125,"CUBE_ROOT",5),(233,"FIBONACCI_INDEX",13)):
            self.assertIn(dict(input=n,operation=operation,output=value),numeric_relations(n))

    def test_pilot_dimensions(self):
        from data.decoder_adapter import query_labels
        from examples.demo import player
        from engine.scenarios import summarize
        from datetime import date
        p=player(120)
        day=date(2026,12,29)
        p.update(next_game={"game_date":day.isoformat()},cutoff="2026-12-28",coverage="CERTIFIED")
        for g in p["game_history"]:
            g["arena"]=p["arena"]
        stats,_=summarize(p,day)
        labels=query_labels(p)
        self.assertEqual(len(labels),34)
        self.assertTrue(set(labels.values())<=stats.keys())
        self.assertEqual(stats["total / arena"]["games"],120)
        projections=build_projections(dict(p,observed=stats))
        self.assertLess(len(projections),sum("next_dd" in r for r in stats.values()))
        p["game_history"][0].pop("arena")
        stats,_=summarize(p,day)
        self.assertNotIn("next_dd",stats["total / arena"])
