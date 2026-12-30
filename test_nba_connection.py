
from nba_api.live.nba.endpoints import boxscore
from nba_api.stats.endpoints import playergamelogs

import pandas as pd


GAME_ID = "0022600462"
SEASON = "2026-27"
SEASON_TYPE = "Regular Season"
REQUEST_TIMEOUT = 60


def extract_dataframe(response, attribute_name):
    frame = getattr(response, attribute_name, None)

    if isinstance(frame, pd.DataFrame):
        return frame

    if frame is not None and hasattr(frame, "get_data_frame"):
        result = frame.get_data_frame()

        if isinstance(result, pd.DataFrame):
            return result

    raise RuntimeError(
        f"No se pudo extraer el DataFrame: {attribute_name}"
    )


def test_box_score():
    print("Probando descarga de Box Score...")
    print("Game ID:", GAME_ID)

    response = boxscore.BoxScore(GAME_ID)
    game = response.game.get_dict()

    print("\nBOX SCORE RECIBIDO")

    played_players = []

    for team_key in ("homeTeam", "awayTeam"):
        team = game[team_key]

        print(
            f"\n{team['teamName']} "
            f"({team['teamTricode']})"
        )

        for player in team["players"]:
            if not player.get("played"):
                continue

            player_id = player.get("personId")

            if not player_id:
                raise RuntimeError(
                    f"Jugador sin personId: {player.get('name')}"
                )

            played_players.append({
                "player_id": int(player_id),
                "name": player["name"],
                "team": team["teamTricode"],
            })

            stats = player["statistics"]

            categories = {
                "PTS": stats.get("points", 0),
                "REB": stats.get("reboundsTotal", 0),
                "AST": stats.get("assists", 0),
                "STL": stats.get("steals", 0),
                "BLK": stats.get("blocks", 0),
            }

            dd_categories = [
                name
                for name, value in categories.items()
                if value >= 10
            ]

            if len(dd_categories) >= 2:
                print(
                    f"DOUBLE DOUBLE: {player['name']} "
                    f"| {categories} "
                    f"| Categorías: {dd_categories}"
                )

    if not played_players:
        raise RuntimeError(
            "El Box Score no contiene jugadores participantes."
        )

    print(
        f"\nJugadores participantes encontrados: "
        f"{len(played_players)}"
    )

    return played_players


def test_player_game_logs(player):
    print("\nProbando NBA Stats PlayerGameLogs...")
    print("Jugador:", player["name"])
    print("Player ID:", player["player_id"])
    print("Temporada:", SEASON)

    response = playergamelogs.PlayerGameLogs(
        player_id_nullable=str(player["player_id"]),
        season_nullable=SEASON,
        season_type_nullable=SEASON_TYPE,
        timeout=REQUEST_TIMEOUT,
    )

    logs = extract_dataframe(
        response,
        "player_game_logs",
    )

    if logs.empty:
        raise RuntimeError(
            "PlayerGameLogs devolvió un historial vacío."
        )

    required_columns = {
        "GAME_ID",
        "GAME_DATE",
        "MATCHUP",
        "DD2",
    }

    missing = required_columns - set(logs.columns)

    if missing:
        raise RuntimeError(
            f"Faltan columnas en PlayerGameLogs: "
            f"{sorted(missing)}"
        )

    print("\nPLAYER GAME LOGS RECIBIDO")
    print("Partidos recuperados:", len(logs))
    print("Columnas DD2:", "DD2" in logs.columns)

    matching_game = logs[
        logs["GAME_ID"].astype(str) == GAME_ID
    ]

    if matching_game.empty:
        raise RuntimeError(
            f"El partido {GAME_ID} no aparece en "
            f"el historial de {player['name']}."
        )

    row = matching_game.iloc[0]

    print("\nPARTIDO VERIFICADO EN PLAYER GAME LOGS")
    print("GAME_ID:", row["GAME_ID"])
    print("GAME_DATE:", row["GAME_DATE"])
    print("MATCHUP:", row["MATCHUP"])
    print("DD2:", row["DD2"])

    dd_value = int(row["DD2"])

    if dd_value not in (0, 1):
        raise RuntimeError(
            f"Valor DD2 inesperado: {dd_value}"
        )

    print("\nPlayerGameLogs comprobado correctamente.")


def main():
    try:
        players = test_box_score()

        # Elegimos un jugador que participó en el partido.
        test_player_game_logs(players[0])

        print("\nPRUEBA COMPLETADA CORRECTAMENTE")

    except Exception as error:
        print("\nERROR:", error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
