
from nba_api.stats.static import players
from engine.gematria import calculate_gematria


DOUBLE_DOUBLE = "DOUBLE DOUBLE"


def get_active_nba_players():
    """Obtiene todos los jugadores activos incluidos en nba_api."""
    active_players = players.get_active_players()

    return sorted(
        active_players,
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
        "valid": len(active_players) > 0 and len(catalog) > 0,
    }
