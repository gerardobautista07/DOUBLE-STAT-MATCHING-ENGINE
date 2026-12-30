
from nba_api.live.nba.endpoints import boxscore


class CDNDataSourceError(Exception):
    pass


def fetch_game_double_doubles(game_id: str) -> list:
    if (
        not isinstance(game_id, str)
        or len(game_id) != 10
        or not game_id.isdigit()
    ):
        raise CDNDataSourceError(
            "GAME_ID debe tener 10 dígitos."
        )

    try:
        response = boxscore.BoxScore(game_id)
        game = response.game.get_dict()

    except Exception as error:
        raise CDNDataSourceError(
            f"Error descargando el partido {game_id}: {error}"
        ) from error

    if str(game.get("gameStatus")) != "3":
        raise CDNDataSourceError(
            f"El partido {game_id} todavía no está finalizado."
        )

    results = []

    for team_key, opponent_key, location in (
        ("homeTeam", "awayTeam", "HOME"),
        ("awayTeam", "homeTeam", "AWAY"),
    ):
        team = game.get(team_key, {})
        opponent = game.get(opponent_key, {})

        team_id = team.get("teamId")
        opponent_id = opponent.get("teamId")

        for player in team.get("players", []):
            if not player.get("played"):
                continue

            stats = player.get("statistics", {})

            categories = {
                "PTS": int(stats.get("points") or 0),
                "REB": int(stats.get("reboundsTotal") or 0),
                "AST": int(stats.get("assists") or 0),
                "STL": int(stats.get("steals") or 0),
                "BLK": int(stats.get("blocks") or 0),
            }

            dd_categories = [
                name
                for name, value in categories.items()
                if value >= 10
            ]

            if len(dd_categories) < 2:
                continue

            results.append({
                "game_id": game_id,
                "game_date": game.get("gameEt", "")[:10],

                "player_id": int(player["personId"]),
                "player_name": player.get("name", ""),

                "team_id": int(team_id) if team_id else None,
                "team_name": team.get("teamName", ""),
                "team_tricode": team.get("teamTricode", ""),
                "team": team.get("teamTricode", ""),

                "opponent_id": (
                    int(opponent_id) if opponent_id else None
                ),
                "opponent_name": opponent.get("teamName", ""),
                "opponent_tricode": opponent.get(
                    "teamTricode", ""
                ),
                "opponent": opponent.get("teamTricode", ""),

                "location": location,

                "dd": 1,
                "dd_categories": dd_categories,
                "statistics": categories,

                "source": "NBA CDN",
            })

    return results
