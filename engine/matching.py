
from engine.milestones import (
    build_milestones,
    build_weekday_milestones,
    build_game_milestones,
)
from engine.gematria import calculate_gematria
from engine.dates import date_analysis


def match_player(player: dict) -> dict:
    milestones = build_milestones(player)
    weekday_milestones = build_weekday_milestones(player)
    game_milestones = build_game_milestones(player)

    player_name = calculate_gematria(
        player["player_name"]
    )

    double_double = calculate_gematria(
        "DOUBLE DOUBLE"
    )

    revelation = calculate_gematria(
        "REVELATION"
    )

    matches = []

    all_dd_milestones = (
        milestones + weekday_milestones
    )

    for milestone in all_dd_milestones:
        for cipher, target in double_double.items():
            if cipher not in player_name:
                continue

            player_value = player_name[cipher]

            if player_value is None or target is None:
                continue

            if milestone["current_dd"] == player_value:
                matches.append({
                    "category": milestone["category"],
                    "type": "PLAYER_NAME_CURRENT_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["current_dd"],
                    "gematria_value": player_value,
                })

            if milestone["next_milestone"] == player_value:
                matches.append({
                    "category": milestone["category"],
                    "type": "PLAYER_NAME_NEXT_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["next_milestone"],
                    "gematria_value": player_value,
                })

            if milestone["current_dd"] == target:
                matches.append({
                    "category": milestone["category"],
                    "type": "DOUBLE_DOUBLE_CURRENT_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["current_dd"],
                    "gematria_value": target,
                })

            if milestone["next_milestone"] == target:
                matches.append({
                    "category": milestone["category"],
                    "type": "DOUBLE_DOUBLE_NEXT_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["next_milestone"],
                    "gematria_value": target,
                })

    date_context = None

    if all(
        field in player
        for field in (
            "birth_date",
            "debut_date",
            "as_of_date",
        )
    ):
        date_context = date_analysis(
            player["birth_date"],
            player["debut_date"],
            player["as_of_date"],
        )

    return {
        "player_name": player["player_name"],
        "player_gematria": player_name,
        "double_double_gematria": double_double,
        "revelation_gematria": revelation,
        "milestones": milestones,
        "weekday_milestones": weekday_milestones,
        "game_milestones": game_milestones,
        "date_analysis": date_context,
        "matches": matches,
    }
