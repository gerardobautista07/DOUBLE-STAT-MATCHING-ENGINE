from nba_api.live.nba.endpoints import scoreboard


def main():
    print("Probando calendario NBA...")

    response = scoreboard.ScoreBoard()

    games = response.games.get_dict()

    print("Fecha del calendario:", response.score_board_date)
    print("Partidos encontrados:", len(games))

    for game in games:
        print(
            game.get("gameId"),
            game.get("awayTeam", {}).get("teamTricode"),
            "@",
            game.get("homeTeam", {}).get("teamTricode"),
        )

    print("PRUEBA COMPLETADA")


if __name__ == "__main__":
    main()
