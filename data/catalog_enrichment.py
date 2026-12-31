"""Optional retrospective metadata only. No writes to history or frozen forecasts."""

from datetime import datetime, timezone
import json
from data.game_schedule import scheduled_contexts
from data.history_sources import nba_page
from engine.daily import get, BASE


def collect(db, snapshot):
    players = [
        json.loads(context)
        for context, in db.execute(
            "SELECT context FROM dd_snapshot WHERE snapshot=?", (snapshot,)
        )
    ]
    names = {
        str(p["PERSON_ID"]): dict(
            first_name=p["PLAYER_FIRST_NAME"], last_name=p["PLAYER_LAST_NAME"]
        )
        for p in nba_page("players")["players"]
    }
    events = {}
    for day in sorted(
        {p["next_game"]["game_date"] for p in players if p.get("next_game")}
    ):
        url = f"{BASE}/scoreboard?dates={day.replace('-','')}"
        for tid, games in scheduled_contexts(get(url)).items():
            for game in games:
                events[game["game_id"] + "/" + tid] = dict(game, url=url)
    return dict(
        snapshot=snapshot,
        observed_at=datetime.now(timezone.utc).isoformat(),
        names=names,
        events=events,
    )


def enrich(p, metadata):
    """Only fill absent metadata when provider and stored identities agree."""
    pid = p.get("nba_player_id")
    name = metadata["names"].get(str(pid))
    if name and not p.get("nba_identity") and p.get("identity_status") == "VERIFIED":
        if name["first_name"] + " " + name["last_name"] == p["full_name"]:
            p["nba_identity"] = dict(
                name,
                id=pid,
                full_name=p["full_name"],
                source="https://www.nba.com/players",
                observed_at=metadata["observed_at"],
            )
    game = p.get("next_game") or {}
    source = metadata["events"].get(
        str(game.get("game_id")) + "/" + str(game.get("team_id"))
    )
    if source and all(
        game.get(k) == source[k]
        for k in (
            "game_id",
            "game_date",
            "team_id",
            "opponent_id",
            "location",
            "season_type",
            "season_end",
        )
    ):
        for role in ("team", "opponent"):
            for suffix in ("", "_city", "_short", "_abbreviation"):
                key = role + suffix
                if not game.get(key) and source.get(key):
                    game[key] = source[key]
        game["metadata_source"] = source["url"]
        game["metadata_observed_at"] = metadata["observed_at"]


if __name__ == "__main__":
    import sys
    from data.history_store import connect_history

    with connect_history(sys.argv[1]) as db:
        result = collect(db, sys.argv[2])
    with open(sys.argv[3], "x") as f:
        json.dump(result, f, ensure_ascii=False)
