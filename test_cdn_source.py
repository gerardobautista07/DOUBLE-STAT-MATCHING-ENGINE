
from nba_api.live.nba.endpoints import boxscore


def main():
    game_id = "0021701224"

    print("PROBANDO BOX SCORE HISTÓRICO")
    print("GAME ID:", game_id)

    try:
        response = boxscore.BoxScore(game_id)
        game = response.game.get_dict()

        print("PARTIDO:", game.get("gameId"))
        print("FECHA:", game.get("gameEt"))
        print("ESTADO:", game.get("gameStatusText"))

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":
    main()
