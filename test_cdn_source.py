
from data.cdn_source import fetch_game_double_doubles


def main():
    game_id = "0022600462"

    results = fetch_game_double_doubles(game_id)

    print("GAME:", game_id)
    print("TOTAL DOUBLE DOUBLES:", len(results))

    for record in results:
        print("\n------------------------------")
        print("PLAYER:", record["player_name"])
        print("PLAYER ID:", record["player_id"])

        print(
            "TEAM:",
            record["team_name"],
            record["team_tricode"],
            record["team_id"],
        )

        print(
            "OPPONENT:",
            record["opponent_name"],
            record["opponent_tricode"],
            record["opponent_id"],
        )

        print("LOCATION:", record["location"])
        print("DD CATEGORIES:", record["dd_categories"])
        print("STATISTICS:", record["statistics"])
        print("SOURCE:", record["source"])


if __name__ == "__main__":
    main()
