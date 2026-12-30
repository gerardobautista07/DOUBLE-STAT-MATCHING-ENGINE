
from collections import Counter

from data.nba_players import (
    get_active_nba_players,
    build_active_player_catalog,
    validate_active_player_catalog,
)


def main():
    print("DESCARGANDO Y CONSTRUYENDO CATALOGO...")

    # Una sola descarga de los jugadores y rosters.
    active_players = get_active_nba_players()

    # Una sola construcción del catálogo gemátrico.
    catalog = build_active_player_catalog(active_players)

    # Reutiliza los jugadores y el catálogo existentes.
    validation = validate_active_player_catalog(
        active_players,
        catalog,
    )

    matched = [
        player
        for player in active_players
        if player["roster_match_status"] == "matched"
    ]

    unmatched = [
        player
        for player in active_players
        if player["roster_match_status"] == "unmatched"
    ]

    team_counts = Counter(
        player["team_abbreviation"]
        for player in matched
    )

    print("\n========== CATALOGO ==========")
    print("JUGADORES NBA:", len(active_players))
    print("COINCIDENCIAS ESPN:", len(matched))
    print("SIN EQUIPO ASIGNADO:", len(unmatched))
    print("EQUIPOS NBA:", len(team_counts))
    print("ENTRADAS GEMATRICAS:", len(catalog))

    print("\n========== DISTRIBUCION ==========")

    for abbreviation, count in sorted(team_counts.items()):
        print(abbreviation, "|", count)

    print("\n========== JUGADORES SIN EQUIPO ==========")

    for player in unmatched:
        print(
            player["id"],
            "|",
            player["full_name"],
        )

    print("\n========== VALIDACION ==========")

    for key, value in validation.items():
        print(f"{key}: {value}")

    print("\n========== FIN ==========")


if __name__ == "__main__":
    main()
