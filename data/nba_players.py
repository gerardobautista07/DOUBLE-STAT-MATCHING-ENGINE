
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
    """Descarga los rosters de los 30 equipos de ESPN."""
    response = requests.get(
        f"{ESPN_BASE_URL}/teams",
        timeout=30,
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

        roster_response = requests.get(
            f"{ESPN_BASE_URL}/teams/{espn_team_id}/roster",
            timeout=30,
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
                continue

            espn_id = str(athlete.get("id") or "")

            if espn_id:
                if espn_id in seen_espn_ids:
                    raise RuntimeError(
                        f"ID de jugador ESPN duplicado: {espn_id}"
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
    Relaciona nombres ESPN con los IDs oficiales de equipos NBA.
    Las equivalencias se declaran explícitamente.
    """
    nba_teams = teams.get_teams()

    crosswalk = {}

    for team in nba_teams:
        key = normalize_name(team["full_name"])

        if key in crosswalk:
            raise RuntimeError(
                f"Nombre de equipo NBA duplicado: "
                f"{team['full_name']}"
            )

        crosswalk[key] = team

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

    official_team_ids = {
        team["id"]
        for team in nba_teams
    }

    if len(official_team_ids) != 30:
        raise RuntimeError(
            "El catálogo oficial NBA no contiene 30 equipos únicos."
        )

    return crosswalk


def get_active_nba_players():
    """
    Usa NBA como fuente de identidad y ESPN como fuente de equipo.

    Conserva todos los jugadores activos NBA.
    Si no existe una coincidencia ESPN, deja el equipo pendiente.
    """
    nba_players = players.get_active_players()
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
    """Genera expresiones y valores gemátricos de cada jugador."""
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


def validate_active_player_catalog():
    """Valida integridad del catálogo de jugadores y equipos."""
    active_players = get_active_nba_players()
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

    return {
        "active_players": len(active_players),
        "catalog_entries": len(catalog),
        "teams": len(assigned_teams),
        "matched_players": (
            len(active_players) - len(unmatched_players)
        ),
        "unassigned_players": len(unmatched_players),
        "duplicate_player_ids": (
            len(player_ids) - len(set(player_ids))
        ),
        "valid": (
            len(active_players) > 0
            and len(catalog) > 0
            and len(player_ids) == len(set(player_ids))
            and len(assigned_teams) == 30
        ),
    }
