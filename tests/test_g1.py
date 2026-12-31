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
