
from nba_api.stats.static import players


def main():
    active_players = players.get_active_players()

    ids = [player["id"] for player in active_players]

    print("NBA STATIC PLAYER AUDIT")
    print("TOTAL JUGADORES:", len(active_players))
    print("IDS UNICOS:", len(set(ids)))
    print("REGISTROS DUPLICADOS:", len(ids) - len(set(ids)))

    print("\nPRIMEROS 15 JUGADORES:")

    for player in active_players[:15]:
        print(
            player["id"],
            "|",
            player["full_name"],
            "| ACTIVO:",
            player["is_active"],
        )


if __name__ == "__main__":
    main()
