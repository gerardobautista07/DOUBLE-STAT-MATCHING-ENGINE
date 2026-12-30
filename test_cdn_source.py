
from data.cdn_source import fetch_game_double_doubles
from data.dd_store import upsert_records


def main():
    game_id = "0022600462"

    results = fetch_game_double_doubles(game_id)

    print("GAME:", game_id)
    print("DETECTED DOUBLE DOUBLES:", len(results))

    for record in results:
        print(
            record["player_name"],
            "|",
            record["team_tricode"],
            "|",
            record["opponent_tricode"],
            "|",
            record["location"],
            "|",
            record["dd_categories"],
        )

    summary = upsert_records(results)

    print("\nHISTORICAL DATABASE")
    print("TOTAL RECORDS:", summary["total_records"])
    print("INSERTED:", summary["inserted"])
    print("UPDATED:", summary["updated"])


if __name__ == "__main__":
    main()
