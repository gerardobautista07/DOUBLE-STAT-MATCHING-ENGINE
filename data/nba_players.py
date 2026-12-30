import time

from nba_api.stats.static import teams
from nba_api.stats.endpoints import commonteamroster
from engine.gematria import calculate_gematria


DOUBLE_DOUBLE = "DOUBLE DOUBLE"


def get_active_nba_players(season="2026-27"):
    """Obtiene jugadores de los rosters NBA de la temporada indicada."""
    active_players = []
    nba_teams = teams.get_teams()

    for team in nba_teams:
        try:
            response = commonteamroster.CommonTeamRoster(
                team_id=team["id"],
                season=season,
                timeout=60,
            )

            roster = response.get_data_frames()[0]

            for _, player in roster.iterrows():
                full_name = str(player["PLAYER"]).strip()
                name_parts = full_name.split()

                active_players.append({
                    "id": int(player["PLAYER_ID"]),
                    "full_name": full_name,
                    "first_name": name_parts[0],
                    "last_name": " ".join(name_parts[1:]),
                    "team_id": team["id"],
                    "team_name": team["full_name"],
                    "team_abbreviation": team["abbreviation"],
                })

            time.sleep(0.6)

        except Exception as error:
            raise RuntimeError(
                f"No se pudo consultar el roster de {team['full_name']}: {error}"
            ) from error

    unique_players = {
        player["id"]: player
        for player in active_players
    }

    return sorted(
        unique_players.values(),
        key=lambda player: player["full_name"].lower()
    )


def build_active_player_catalog():
    """Genera variantes y valores gemátricos de cada jugador activo."""
    catalog = []

    for player in get_active_nba_players():
        full_name = player["full_name"]
        first_name = player["first_name"]
        last_name = player["last_name"]

        expressions = [
            (full_name, "full_name"),
            (first_name, "first_name"),
            (last_name, "last_name"),
            (f"{last_name} {first_name}", "last_first"),
            (f"{full_name} {DOUBLE_DOUBLE}", "full_name_plus_dd"),
            (f"{first_name} {DOUBLE_DOUBLE}", "first_name_plus_dd"),
            (f"{last_name} {DOUBLE_DOUBLE}", "last_name_plus_dd"),
        ]

        seen = set()

        for expression, expression_type in expressions:
            if expression in seen:
                continue

            seen.add(expression)

            catalog.append({
                "player_id": player["id"],
                "player": full_name,
                "team": player["team_name"],
                "team_abbreviation": player["team_abbreviation"],
                "expression": expression,
                "type": expression_type,
                "gematria": calculate_gematria(expression),
            })

    return catalog


def validate_active_player_catalog():
    active_players = get_active_nba_players()
    catalog = build_active_player_catalog()

    return {
        "active_players": len(active_players),
        "catalog_entries": len(catalog),
        "teams": len({
            player["team_id"] for player in active_players
        }),
        "valid": (
            len(active_players) > 0
            and len(catalog) > 0
            and len({
                player["team_id"] for player in active_players
            }) == 30
        ),
    }
