from datetime import date

from data.nba_source import (
    fetch_season_logs,
    NBADataSourceError,
)

# Nikola Jokic: ID NBA 203999
PLAYER_ID = 203999

# Temporada actual al 29 de diciembre de 2026
SEASON = "2026-27"

SEASON_TYPE = "Regular Season"


def main():
    print("Probando conexión con NBA Stats...")
    print(f"Jugador ID: {PLAYER_ID}")
    print(f"Temporada: {SEASON}")

    try:
        logs = fetch_season_logs(
            PLAYER_ID,
            SEASON,
            SEASON_TYPE,
        )

        print("\nCONEXIÓN EXITOSA")
        print(f"Partidos recibidos: {len(logs)}")
        print(f"Columnas recibidas: {list(logs.columns)}")

        if "DD2" in logs.columns:
            print("\nColumna DD2 encontrada.")
            print(
                "Double Doubles detectados:",
                int(logs["DD2"].sum())
            )
        else:
            print("\nATENCIÓN: NBA Stats no devolvió la columna DD2.")

    except NBADataSourceError as error:
        print("\nERROR DE CONEXIÓN:")
        print(error)


if __name__ == "__main__":
    main()
