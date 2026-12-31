"""Provenance for names and scheduled team expressions. Never change identity status."""

from functools import lru_cache
from data.nba_teams import NBA_TEAMS
from engine.scenarios import surname

TEAMS = {t["abbreviation"]: t for t in NBA_TEAMS}


@lru_cache(maxsize=1)
def static_players():
    from nba_api.stats.static.players import get_players

    return {str(p["id"]): p for p in get_players()}


def player_names(record):
    full = record["full_name"]
    pid = record.get("nba_player_id")
    if pid and record.get("identity_status") == "VERIFIED":
        stored = record.get("nba_identity") or {}
        if str(stored.get("id")) == str(pid) and all(
            stored.get(k) for k in ("first_name", "last_name", "full_name")
        ):
            return stored
        cached = static_players().get(str(pid))
        if (
            cached
            and cached["full_name"] == full
            and cached.get("first_name")
            and cached.get("last_name")
        ):
            return dict(
                id=pid,
                first_name=cached["first_name"],
                last_name=cached["last_name"],
                full_name=full,
                source="nba_api.stats.static.players",
            )
    return dict(
        full_name=full,
        first_name=full.split()[0],
        last_name=surname(full),
        source="display_name_heuristic",
    )


def resolve(record):
    game = record["next_game"]
    names = player_names(record)
    sources = dict(player=names, fields={}, differences=[])
    aliases = list(record.get("verified_aliases") or ())
    if names["full_name"] != record["full_name"]:
        aliases.append(record["full_name"])
    context = dict(
        player=names["full_name"],
        first_name=names["first_name"],
        last_name=names["last_name"],
        player_aliases=aliases,
    )
    for role in ("team", "opponent"):
        internal = TEAMS[record[role]]
        context[role + "_aliases"] = internal["aliases"]
        for suffix, key in (
            ("", "name"),
            ("_city", "city"),
            ("_short", "nickname"),
            ("_abbreviation", "abbreviation"),
        ):
            field = role + suffix
            value = game.get(field)
            value = value.strip() if isinstance(value, str) else ""
            fallback = internal[key]
            if value and value != fallback:
                sources["differences"].append(
                    dict(field=field, espn=value, internal=fallback)
                )
            context[field] = value or fallback
            sources["fields"][field] = "ESPN_SCOREBOARD" if value else "NBA_TEAMS"
    return context, sources
