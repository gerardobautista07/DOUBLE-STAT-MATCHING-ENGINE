from data.cdn_source import fetch_game_double_doubles


GAME_ID = "0022600462"


def main():
    print("Probando recolector de Double Doubles...")
    print(f"Game ID: {GAME_ID}")

    results = fetch_game_double_doubles(GAME_ID)

    print(f"\nDouble Doubles encontrados: {len(results)}")

    for player in results:
        print(
            f"{player['player_name']} | "
            f"{player['team']} vs {player['opponent']} | "
            f"{player['dd_categories']} | "
            f"Jugador ID: {player['player_id']}"
        )

    print("\nPRUEBA COMPLETADA")


if __name__ == "__main__":
    main()
