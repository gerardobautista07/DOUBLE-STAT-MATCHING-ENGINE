
import re
import unicodedata
import requests

from nba_api.stats.static import players, teams

from engine.gematria import calculate_gematria


DOUBLE_DOUBLE = "DOUBLE DOUBLE"

ESPN_BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)

REQUEST_TIMEOUT = 30


def normalize_name(name):
    """Normaliza nombres eliminando acentos, espacios y sufijos."""
    name = unicodedata.normalize(
        "NFKD",
        str(name).casefold(),
    )

    name = "".join(
        char
        for char in name
        if not unicodedata.combining(char)
    )

    name = re.sub(
        r"\b(jr|sr|ii|iii|iv|v)\b",
        "",
        name,
    )

    return re.sub(r"[^a-z0-9]", "", name)


def get_espn_rosters():
    """Descarga y consolida los rosters de los 30 equipos ESPN."""
    with requests.Session() as session:
        response = session.get(
            f"{ESPN_BASE_URL}/teams",
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        teams_data = (
            response.json()["sports"][0]["leagues"][0]["teams"]
        )

        if len(teams_data) != 30:
            raise RuntimeError(
                f"Se esperaban 30 equipos ESPN; "
                f"recibidos: {len(teams_data)}"
            )

        records = []
        seen_team_ids = set()
        seen_espn_ids = set()

        for item in teams_data:
            team = item["team"]
            espn_team_id = str(team["id"])

            if espn_team_id in seen_team_ids:
                raise RuntimeError(
                    f"ID de equipo ESPN duplicado: {espn_team_id}"
                )

            seen_team_ids.add(espn_team_id)

            roster_response = session.get(
                f"{ESPN_BASE_URL}/teams/{espn_team_id}/roster",
                timeout=REQUEST_TIMEOUT,
            )
            roster_response.raise_for_status()

            athletes = roster_response.json().get(
                "athletes",
                [],
            )

            for athlete in athletes:
                name = (
                    athlete.get("fullName")
                    or athlete.get("displayName")
                )

                if not name:
                    raise RuntimeError(f"Jugador ESPN sin nombre en equipo {espn_team_id}")

                espn_id = str(athlete.get("id") or "")

                if not espn_id:
                    raise RuntimeError(f"Jugador ESPN sin ID: {name}")

                if espn_id:
                    if espn_id in seen_espn_ids:
                        raise RuntimeError(
                            "ID de jugador ESPN duplicado: "
                            f"{espn_id}"
                        )

                    seen_espn_ids.add(espn_id)

                records.append({
                    "name": name,
                    "normalized_name": normalize_name(name),
                    "espn_id": espn_id,
                    "espn_team_id": espn_team_id,
                    "espn_team_name": team["displayName"],
                    "espn_abbreviation": team["abbreviation"],
                })

    return records


def build_team_crosswalk():
    """
    Relaciona los nombres ESPN con los equipos oficiales NBA.
    Conserva los IDs, nombres y abreviaturas oficiales NBA.
    """
    nba_teams = teams.get_teams()

    if len(nba_teams) != 30:
        raise RuntimeError(
            f"Se esperaban 30 equipos NBA; recibidos: {len(nba_teams)}"
        )

    crosswalk = {}
    official_team_ids = set()

    for team in nba_teams:
        key = normalize_name(team["full_name"])

        if key in crosswalk:
            raise RuntimeError(
                f"Nombre de equipo NBA duplicado: "
                f"{team['full_name']}"
            )

        if team["id"] in official_team_ids:
            raise RuntimeError(
                f"ID de equipo NBA duplicado: {team['id']}"
            )

        crosswalk[key] = team
        official_team_ids.add(team["id"])

    aliases = {
        "LA Clippers": "Los Angeles Clippers",
    }

    for alias, official_name in aliases.items():
        alias_key = normalize_name(alias)
        official_key = normalize_name(official_name)

        if official_key not in crosswalk:
            raise RuntimeError(
                f"No existe el equipo NBA oficial: {official_name}"
            )

        crosswalk[alias_key] = crosswalk[official_key]

    return crosswalk


def get_active_nba_players(nba_players=None, espn_players=None):
    """
    NBA es la fuente de identidad de los jugadores.
    ESPN es la fuente de asignación de equipos.

    Los jugadores sin coincidencia se conservan sin equipo asignado.
    """
    if nba_players is None:
        nba_players = players.get_active_players()
    if espn_players is None:
        espn_players = get_espn_rosters()
    team_crosswalk = build_team_crosswalk()

    nba_by_name = {}

    for player in nba_players:
        key = normalize_name(player["full_name"])

        if key in nba_by_name:
            raise RuntimeError(
                f"Nombre NBA ambiguo: {player['full_name']}"
            )

        nba_by_name[key] = player

    espn_by_name = {}

    for player in espn_players:
        key = player["normalized_name"]

        if key in espn_by_name:
            raise RuntimeError(
                f"Nombre ESPN ambiguo: {player['name']}"
            )

        espn_by_name[key] = player

    active_players = []

    for key, player in nba_by_name.items():
        full_name = player["full_name"]
        espn_player = espn_by_name.get(key)
        team_data = None

        if espn_player:
            team_key = normalize_name(
                espn_player["espn_team_name"]
            )

            team_data = team_crosswalk.get(team_key)

            if team_data is None:
                raise RuntimeError(
                    "Equipo ESPN sin correspondencia NBA: "
                    f"{espn_player['espn_team_name']}"
                )

        active_players.append({
            "id": int(player["id"]),
            "full_name": full_name,
            "espn_player_id": espn_player["espn_id"] if espn_player else None,
            "first_name": player["first_name"],
            "last_name": player["last_name"],

            "team_id": (
                team_data["id"]
                if team_data else None
            ),
            "team_name": (
                team_data["full_name"]
                if team_data else None
            ),
            "team_abbreviation": (
                team_data["abbreviation"]
                if team_data else None
            ),

            "team_source_id": (
                espn_player["espn_team_id"]
                if espn_player else None
            ),
            "team_source_name": (
                espn_player["espn_team_name"]
                if espn_player else None
            ),

            "roster_match_status": (
                "matched"
                if espn_player else "unmatched"
            ),
        })

    return sorted(
        active_players,
        key=lambda player: player["full_name"].lower(),
    )


def build_active_player_catalog(active_players=None):
    """
    Genera las expresiones y valores gemátricos de los jugadores.
    Acepta una lista existente para evitar descargar los datos otra vez.
    """
    if active_players is None:
        active_players = get_active_nba_players()

    catalog = []

    for player in active_players:
        full_name = player["full_name"]
        first_name = player["first_name"]
        last_name = player["last_name"]

        expressions = [
            (full_name, "full_name"),
            (first_name, "first_name"),
            (last_name, "last_name"),
            (f"{last_name} {first_name}", "last_first"),
            (f"{full_name} {DOUBLE_DOUBLE}", "full_name_plus_dd"),
            (f"{first_name} {DOUBLE_DOUBLE}", "first_name_plus_dd"),
            (f"{last_name} {DOUBLE_DOUBLE}", "last_name_plus_dd"),
        ]

        seen = set()

        for expression, expression_type in expressions:
            if expression in seen:
                continue

            seen.add(expression)

            catalog.append({
                "player_id": player["id"],
                "espn_player_id": player.get("espn_player_id"),
                "player": full_name,
                "team_id": player.get("team_id"),
                "team": player.get("team_name"),
                "team_abbreviation": player.get(
                    "team_abbreviation"
                ),
                "roster_match_status": player.get(
                    "roster_match_status",
                    "unknown",
                ),
                "expression": expression,
                "type": expression_type,
                "gematria": calculate_gematria(expression),
            })

    return catalog


def validate_active_player_catalog(
    active_players=None,
    catalog=None,
):
    """
    Valida el catálogo reutilizando los datos existentes.

    Si recibe jugadores y catálogo, no descarga ESPN ni
    vuelve a calcular las expresiones gemátricas.
    """
    if active_players is None:
        active_players = get_active_nba_players()

    if catalog is None:
        catalog = build_active_player_catalog(active_players)

    player_ids = [
        player["id"]
        for player in active_players
    ]

    assigned_teams = {
        player["team_id"]
        for player in active_players
        if player["team_id"] is not None
    }

    unmatched_players = [
        player
        for player in active_players
        if player["team_id"] is None
    ]

    duplicate_player_ids = (
        len(player_ids) - len(set(player_ids))
    )

    valid = (
        len(active_players) > 0
        and len(catalog) > 0
        and duplicate_player_ids == 0
        and len(assigned_teams) == 30
    )

    return {
        "active_players": len(active_players),
        "catalog_entries": len(catalog),
        "teams": len(assigned_teams),
        "matched_players": (
            len(active_players) - len(unmatched_players)
        ),
        "unassigned_players": len(unmatched_players),
        "duplicate_player_ids": duplicate_player_ids,
        "valid": valid,
    }


def build_active_identity_inventory(nba_players=None, espn_players=None):
    """Inventario de candidatos activos de ambas fuentes; no elimina discrepancias.

    La coincidencia de nombre normalizado es provisional. El inventario no
    convierte un ID ESPN en un ID NBA ni declara verificada una identidad.
    """
    if nba_players is None:
        nba_players = players.get_active_players()
    if espn_players is None:
        espn_players = get_espn_rosters()

    nba_rows = get_active_nba_players(nba_players, espn_players)
    if len({row["id"] for row in nba_rows}) != len(nba_rows):
        raise RuntimeError("IDs NBA duplicados en el inventario.")

    matched_espn_ids = {
        row["espn_player_id"] for row in nba_rows
        if row["espn_player_id"] is not None
    }
    espn_ids = [row["espn_id"] for row in espn_players]
    if any(not value for value in espn_ids) or len(set(espn_ids)) != len(espn_ids):
        raise RuntimeError("IDs ESPN ausentes o duplicados.")

    inventory = []
    for row in nba_rows:
        inventory.append({
            "nba_player_id": row["id"],
            "espn_player_id": row["espn_player_id"],
            "full_name": row["full_name"],
            "nba_team_id": row["team_id"],
            "espn_team_id": row["team_source_id"],
            "team": row["team_name"],
            "identity_status": (
                "NAME_MATCH_PENDING_VERIFICATION"
                if row["espn_player_id"] is not None else "NBA_ONLY"
            ),
        })

    team_crosswalk = build_team_crosswalk()
    for row in espn_players:
        if row["espn_id"] in matched_espn_ids:
            continue
        team = team_crosswalk.get(normalize_name(row["espn_team_name"]))
        if team is None:
            raise RuntimeError(f"Equipo ESPN sin correspondencia NBA: {row['espn_team_name']}")
        inventory.append({
            "nba_player_id": None,
            "espn_player_id": row["espn_id"],
            "full_name": row["name"],
            "nba_team_id": team["id"],
            "espn_team_id": row["espn_team_id"],
            "team": team["full_name"],
            "identity_status": "ESPN_ONLY",
        })

    nba_count = sum(row["nba_player_id"] is not None for row in inventory)
    espn_count = sum(row["espn_player_id"] is not None for row in inventory)
    if nba_count != len(nba_players) or espn_count != len(espn_players):
        raise RuntimeError("Se perdieron identidades durante la conciliacion.")
    return sorted(inventory, key=lambda row: row["full_name"].casefold())


def audit_active_identity_inventory():
    """Solo lectura; imprime balance y todas las discrepancias de identidad."""
    from collections import Counter

    inventory = build_active_identity_inventory()
    status = Counter(row["identity_status"] for row in inventory)
    print("=== INVENTARIO DE JUGADORES ACTIVOS: NBA Y ESPN ===")
    print("Registros candidatos (union, no total de personas verificadas):", len(inventory))
    print("IDs NBA conservados:", sum(row["nba_player_id"] is not None for row in inventory))
    print("IDs ESPN conservados:", sum(row["espn_player_id"] is not None for row in inventory))
    for key in ("NAME_MATCH_PENDING_VERIFICATION", "NBA_ONLY", "ESPN_ONLY"):
        print(f"{key}: {status[key]}")
    for row in inventory:
        if row["identity_status"] != "NAME_MATCH_PENDING_VERIFICATION":
            print(f"PENDIENTE: {row['full_name']} | NBA={row['nba_player_id']} "
                  f"| ESPN={row['espn_player_id']} | {row['identity_status']}")
    print("Inventario conservado; identidad y disponibilidad requieren validacion.")


if __name__ == "__main__":
    audit_active_identity_inventory()
