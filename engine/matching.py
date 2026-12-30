from engine.milestones import build_milestones
from engine.gematria import calculate_gematria


def match_player(player: dict) -> dict:
    milestones = build_milestones(player)

    player_name = calculate_gematria(player["player_name"])
    double_double = calculate_gematria("DOUBLE DOUBLE")

    matches = []

    for milestone in milestones:
        for cipher, target in double_double.items():
            if cipher not in player_name:
                continue

            player_value = player_name[cipher]

            if player_value is None or target is None:
                continue

            if milestone["current_dd"] == player_value:
                matches.append({
                    "category": milestone["category"],
                    "type": "CURRENT_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["current_dd"],
                    "gematria_value": player_value,
                })

            if milestone["next_milestone"] == player_value:
                matches.append({
                    "category": milestone["category"],
                    "type": "NEXT_MILESTONE",
                    "cipher": cipher,
                    "dd_value": milestone["next_milestone"],
                    "gematria_value": player_value,
                })

            if milestone["current_dd"] == target:
                matches.append({
                    "category": milestone["category"],
                    "type": "DOUBLE_DOUBLE_EXACT",
                    "cipher": cipher,
                    "dd_value": milestone["current_dd"],
                    "gematria_value": target,
                })

            if milestone["next_milestone"] == target:
                matches.append({
                    "category": milestone["category"],
                    "type": "DOUBLE_DOUBLE_NEXT",
                    "cipher": cipher,
                    "dd_value": milestone["next_milestone"],
                    "gematria_value": target,
                })

    return {
        "player_name": player["player_name"],
        "player_gematria": player_name,
        "double_double_gematria": double_double,
        "milestones": milestones,
        "matches": matches,
    }
