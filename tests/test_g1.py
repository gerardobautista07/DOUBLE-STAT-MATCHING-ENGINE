import unittest
from data.game_schedule import scheduled_contexts
from data.decoder_adapter import payload
from engine.decoder import decode_game


class Sources(unittest.TestCase):
    def test_provider_context(self):
        teams = [
            dict(
                id="1",
                displayName="Boston Celtics",
                name="Celtics",
                location="Boston",
                abbreviation="BOS",
            ),
            dict(
                id="2",
                displayName="Cleveland Cavaliers",
                name="Cavs",
                location="Cleveland",
                abbreviation="CLE",
            ),
        ]
        event = dict(
            season=dict(year=2027, type=2),
            competitions=[
                dict(
                    id="g",
                    date="2026-12-31T01:00:00Z",
                    status={"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
                    competitors=[
                        dict(homeAway=side, team=t)
                        for side, t in zip(("home", "away"), teams)
                    ],
                )
            ],
        )
        game = scheduled_contexts({"events": [event]})["1"][0]
        identity = dict(
            id=1,
            first_name="José Luis",
            last_name="de León Jr.",
            full_name="José Luis de León Jr.",
            source="NBA",
        )
        p = dict(
            team="BOS",
            opponent="CLE",
            full_name="J. de León",
            nba_player_id=1,
            identity_status="VERIFIED",
            nba_identity=identity,
            birth_date=None,
            debut_date=None,
            next_game=game,
            coverage="PENDING",
            cutoff="2026-12-29",
        )
        d = decode_game(player_id="1", **payload(p))
        for key, name in (
            ("first_name", "José Luis"),
            ("last_name", "de León Jr."),
            ("player", identity["full_name"]),
        ):
            self.assertEqual(
                d["catalog"][key + "_dd"]["phrase"], name + " DOUBLE DOUBLE"
            )
            self.assertEqual(len(d["catalog"][key + "_dd"]["ciphers"]), 8)
        self.assertEqual(d["catalog"]["opponent_short"]["phrase"], "Cavs")
        self.assertEqual(
            d["catalog_sources"]["differences"][0]["internal"], "Cavaliers"
        )
        self.assertEqual(d["catalog"]["team_abbreviation"]["phrase"], "BOS")
        del game["team_city"]
        p["identity_status"] = "IDENTITY_CONFLICT"
        info = payload(p)["provenance"]
        self.assertEqual(info["fields"]["team_city"], "NBA_TEAMS")
        self.assertEqual(info["player"]["source"], "display_name_heuristic")


class Radar(unittest.TestCase):
    def test_independent_alert(self):
        from unittest.mock import patch
        from data.decoder_adapter import build_projections

        for phase in ("Regular Season", "Playoffs", "total"):
            label = phase + " / carrera"
            stats = dict(games=665, dd=17, next_game=666, next_dd=18, last_dd=None)
            projections = build_projections(
                dict(
                    coverage="COUNT_RECONCILED",
                    cutoff="2026-12-29",
                    observed={label: stats},
                )
            )

            def decode():
                return decode_game(
                    player_id="x",
                    game_date="2026-12-31",
                    context={},
                    projections=projections,
                )["alerts_666"]

            with patch("engine.decoder.scan_milestones", return_value=[]):
                self.assertEqual(decode()[0]["label"], label)
                projections[0]["applies"] = False
                self.assertFalse(decode())
                projections[0].update(applies=True, coverage_status="PENDING")
                self.assertFalse(decode())

    def test_repeated_names_and_aliases(self):
        from engine.convergence import ranked_links, numerical_bridges

        r = dict(
            expression="ABC",
            value=46,
            expression_role="team",
            operation="EXACT_EQUALITY",
            counter="dd",
        )
        self.assertFalse(ranked_links([r, dict(r, expression_role="arena")], []))
        alias = dict(
            r, expression_role="team_alias_0", expression="DEF", counter="games"
        )
        self.assertFalse(numerical_bridges([r, alias], []))


class Counters(unittest.TestCase):
    def test_distinct_dd_and_missing(self):
        from engine.scenarios import summarize
        from examples.demo import player
        from datetime import date

        p = player(46)
        p.update(coverage="CERTIFIED", identity_status="VERIFIED")
        for i, g in enumerate(p["game_history"]):
            g.update(dd=1, sports_dd=int(i > 0))
        sports = {}
        stats, _ = summarize(p, date(2026, 12, 29), sports=sports)
        career = "total / carrera"
        self.assertEqual(stats[career]["dd"], 46)
        self.assertEqual(sports[career]["dd"], 45)
        self.assertEqual(sports[career]["next_dd"], 46)
        p["game_history"][0]["sports_dd"] = None
        summarize(p, date(2026, 12, 29), sports=sports)
        self.assertIsNone(sports[career])
        self.assertIsNotNone(sports["total / HOME"])


class Experimental(unittest.TestCase):
    def test_prior_roles_and_bootstrap(self):
        from sports_probability.role_proxy import prior_roles
        from sports_probability.monte_carlo import simulate_dd
        from sports_probability.dd_pathways import joint_pathways

        rows = [
            dict(date=i, player_id="1", game_id=str(i), position=pos)
            for i, pos in enumerate(("SF", "PG", "C"))
        ]
        result = list(prior_roles(rows))
        self.assertIsNone(result[0]["role_proxy"])
        self.assertEqual(result[-1]["role_proxy"], {"SF": 0.5, "PG": 0.5})
        self.assertFalse(result[-1]["pregame_verified"])
        stats = [(10, 0, 10), (10, 0, 0)] * 10
        simulated = simulate_dd(stats, draws=1000)
        self.assertAlmostEqual(
            simulated["exact_weighted_rate"], joint_pathways(stats)["dd"]
        )

    def test_calendar_without_invented_debut(self):
        decoded = decode_game(
            player_id="test",
            game_date="2026-02-28",
            context={},
            birth_date="2000-02-29",
            projections=[],
        )
        calendar = decoded["calendar"]
        self.assertEqual(calendar["birthday"]["last_birthday"], "2026-02-28")
        self.assertEqual(len(calendar["game"]["values"]), 6)
        self.assertIsNone(calendar["debut"])


class ArchivedMetadata(unittest.TestCase):
    def test_only_fill_verified_gaps(self):
        from data.catalog_enrichment import enrich
        from engine.universal import export

        game = dict(
            game_id="g",
            team_id="1",
            opponent_id="2",
            game_date="2026-12-31",
            location="HOME",
            season_type="REGULAR",
            season_end=2027,
            team_city="Verified",
        )
        p = dict(
            nba_player_id=7,
            identity_status="VERIFIED",
            full_name="José Luis Pérez",
            next_game=game,
        )
        source = dict(
            game,
            url="fixture",
            team_city="Unexpected",
            opponent_city="Boston",
            opponent_id="3",
        )
        metadata = dict(
            names={"7": dict(first_name="José Luis", last_name="Pérez")},
            events={"g/1": source},
            observed_at="fixture",
        )
        enrich(p, metadata)
        self.assertEqual(p["nba_identity"]["first_name"], "José Luis")
        self.assertNotIn("opponent_city", game)
        source["opponent_id"] = "2"
        enrich(p, metadata)
        self.assertEqual(game["team_city"], "Verified")
        self.assertEqual(game["opponent_city"], "Boston")
        with self.assertRaises(ValueError):
            export(None, None, None, freeze=True, metadata=metadata)
