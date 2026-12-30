from nba_api.live.nba.endpoints import boxscore

GAME_ID = "0022600462"


def main():
    print("Probando descarga de Box Score...")
    print("Game ID:", GAME_ID)

    try:
        response = boxscore.BoxScore(GAME_ID)
        game = response.game.get_dict()

        print("\nBOX SCORE RECIBIDO")

        for team_key in ("homeTeam", "awayTeam"):
            team = game[team_key]

            print(f"\n{team['teamName']} ({team['teamTricode']})")

            for player in team["players"]:
                if not player.get("played"):
                    continue

                stats = player["statistics"]

                categories = {
                    "PTS": stats.get("points", 0),
                    "REB": stats.get("reboundsTotal", 0),
                    "AST": stats.get("assists", 0),
                    "STL": stats.get("steals", 0),
                    "BLK": stats.get("blocks", 0),
                }

                dd_categories = [
                    name for name, value in categories.items()
                    if value >= 10
                ]

                if len(dd_categories) >= 2:
                    print(
                        f"DOUBLE DOUBLE: {player['name']} "
                        f"| {categories} "
                        f"| Categorías: {dd_categories}"
                    )

        print("\nPRUEBA COMPLETADA")

    except Exception as error:
        print("ERROR:", error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
