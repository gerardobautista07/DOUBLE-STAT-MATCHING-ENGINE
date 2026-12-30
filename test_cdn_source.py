from nba_api.live.nba.endpoints import boxscore


def main():
    game_id = "0022600462"

    response = boxscore.BoxScore(game_id)
    game = response.game.get_dict()

    print("GAME:", game.get("gameId"))
    print("FECHA:", game.get("gameEt"))

    for key in ("homeTeam", "awayTeam"):
        team = game.get(key, {})

        print("\n", key)
        print("TEAM ID:", team.get("teamId"))
        print("TRICODE:", team.get("teamTricode"))
        print("TEAM NAME:", team.get("teamName"))

        for player in team.get("players", []):
            print(
                player.get("personId"),
                player.get("name"),
                player.get("teamId"),
            )


if __name__ == "__main__":
    main()
