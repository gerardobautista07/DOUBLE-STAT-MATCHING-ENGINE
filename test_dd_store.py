from nba_api.live.nba.endpoints import scoreboard, boxscore

from data.dd_store import (
    upsert_records,
    get_player_summary,
)


def collect_daily_dds():
    response = scoreboard.ScoreBoard()
    games = response.games.get_dict()

    all_dds = []

    for game in games:
        game_id = game["gameId"]

        print(f"Consultando {game_id}...")

        result = boxscore.BoxScore(game_id)
        data = result.game.get_dict()

        game_date = data.get("gameEt", "")[:10]

        for team_key, opponent_key, location in (
            ("homeTeam", "awayTeam", "HOME"),
            ("awayTeam", "homeTeam", "AWAY"),
        ):
            team = data.get(team_key, {})
            opponent = data.get(opponent_key, {})

            for player in team.get("players", []):
                if not player.get("played"):
                    continue

                stats = player.get("statistics", {})

                values = {
                    "PTS": int(stats.get("points") or 0),
                    "REB": int(stats.get("reboundsTotal") or 0),
                    "AST": int(stats.get("assists") or 0),
                    "STL": int(stats.get("steals") or 0),
                    "BLK": int(stats.get("blocks") or 0),
                }

                categories = [
                    name for name, value in values.items()
                    if value >= 10
                ]

                if len(categories) < 2:
                    continue

                all_dds.append({
                    "game_id": game_id,
                    "game_date": game_date,
                    "player_id": int(player["personId"]),
                    "player_name": player.get("name", ""),
                    "team": team.get("teamTricode", ""),
                    "opponent": opponent.get("teamTricode", ""),
                    "location": location,
                    "dd_categories": categories,
                    "statistics": values,
                })

    return all_dds


def main():
    print("INICIANDO MOTOR HISTÓRICO DD")

    records = collect_daily_dds()

    result = upsert_records(records)

    print("\nRESULTADO DEL ALMACENAMIENTO")
    print(result)

    if records:
        player_id = records[0]["player_id"]

        summary = get_player_summary(player_id)

        print("\nRESUMEN DEL JUGADOR")
        print(summary["player_name"])
        print("DD carrera:", summary["career_dd"])
        print("DD local:", summary["home_dd"])
        print("DD visitante:", summary["away_dd"])
        print("Último DD:", summary["last_dd_date"])

    print("\nMOTOR HISTÓRICO COMPLETADO")


if __name__ == "__main__":
    main()
