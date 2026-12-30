from nba_api.live.nba.endpoints import scoreboard


def main():
    print("Probando CDN de NBA...")

    try:
        board = scoreboard.ScoreBoard()
        games = board.games.get_dict()

        print("CONEXIÓN CDN EXITOSA")
        print("Partidos recibidos:", len(games))

        if games:
            print("Primer partido:")
            print(games[0])

    except Exception as error:
        print("ERROR CDN:", error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
