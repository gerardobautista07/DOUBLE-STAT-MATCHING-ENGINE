from data.nba_source import (
    fetch_season_logs,
    NBADataSourceError,
)

PLAYER_ID = 203999
SEASON = "2026-27"
SEASON_TYPE = "Regular Season"


def main():
    print("Probando conexión con NBA Stats...")

    try:
        logs = fetch_season_logs(
            PLAYER_ID,
            SEASON,
            SEASON_TYPE,
        )

        print("CONEXIÓN EXITOSA")
        print(f"Partidos recibidos: {len(logs)}")
        print(f"Columnas: {list(logs.columns)}")

        if "DD2" not in logs.columns:
            raise NBADataSourceError(
                "NBA Stats no devolvió la columna DD2."
            )

        print(
            "Double Doubles:",
            int(logs["DD2"].sum())
        )

    except Exception as error:
        print(f"ERROR: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
