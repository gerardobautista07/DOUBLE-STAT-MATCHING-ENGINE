
from nba_api.stats.endpoints import leaguegamefinder


def main():
    print("PROBANDO CONSULTA HISTÓRICA NBA")

    try:
        finder = leaguegamefinder.LeagueGameFinder(
            season_nullable="2025-26",
            league_id_nullable="00",
            timeout=60,
        )

        games = finder.get_data_frames()[0]

        print("PARTIDOS ENCONTRADOS:", len(games))
        print(games.head(10).to_string(index=False))

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":
    main()
