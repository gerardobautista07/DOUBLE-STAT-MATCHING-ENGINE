from nba_api.live.nba.endpoints import scoreboard, boxscore


def main():
    print("INICIANDO RECOLECCIÓN DIARIA DE DD")

    response = scoreboard.ScoreBoard()
    games = response.games.get_dict()

    print("Fecha:", response.score_board_date)
    print("Partidos:", len(games))

    total_dd = 0

    for game in games:
        game_id = game["gameId"]

        print(f"\nConsultando partido: {game_id}")

        try:
            result = boxscore.BoxScore(game_id)
            data = result.game.get_dict()

            for team_key in ("homeTeam", "awayTeam"):
                team = data.get(team_key, {})

                for player in team.get("players", []):
                    if not player.get("played"):
                        continue

                    stats = player.get("statistics", {})

                    values = [
                        int(stats.get("points") or 0),
                        int(stats.get("reboundsTotal") or 0),
                        int(stats.get("assists") or 0),
                        int(stats.get("steals") or 0),
                        int(stats.get("blocks") or 0),
                    ]

                    categories = [
                        name for name, value in zip(
                            ["PTS", "REB", "AST", "STL", "BLK"],
                            values
                        )
                        if value >= 10
                    ]

                    if len(categories) >= 2:
                        total_dd += 1
                        print(
                            player.get("name"),
                            team.get("teamTricode"),
                            categories
                        )

        except Exception as error:
            print("ERROR:", game_id, error)

    print("\nTOTAL DD DEL DÍA:", total_dd)
    print("RECOLECCIÓN COMPLETADA")


if __name__ == "__main__":
    main()
