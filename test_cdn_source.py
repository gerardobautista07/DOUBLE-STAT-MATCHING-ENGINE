
import re
import unicodedata
import requests

from nba_api.stats.static import players


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def normalize_name(name):
    """Normaliza nombres para comparar NBA y ESPN."""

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


def get_espn_players():
    """Descarga los rosters de los 30 equipos de ESPN."""

    response = requests.get(
        f"{BASE_URL}/teams",
        timeout=30,
    )
    response.raise_for_status()

    teams = (
        response.json()["sports"][0]["leagues"][0]["teams"]
    )

    if len(teams) != 30:
        raise RuntimeError(
            f"Se esperaban 30 equipos y se recibieron {len(teams)}."
        )

    espn_players = []

    for item in teams:
        team = item["team"]

        roster_response = requests.get(
            f"{BASE_URL}/teams/{team['id']}/roster",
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

            espn_players.append({
                "name": name,
                "team": team["displayName"],
                "team_abbreviation": team["abbreviation"],
                "espn_id": athlete.get("id"),
            })

    return espn_players


def build_name_map(records, name_field):
    """Agrupa registros por nombre normalizado."""

    result = {}

    for record in records:
        key = normalize_name(record[name_field])

        if key:
            result.setdefault(key, []).append(record)

    return result


def main():
    print("DESCARGANDO CATALOGO NBA...")

    nba_players = players.get_active_players()

    print("DESCARGANDO ROSTERS ESPN...")

    espn_players = get_espn_players()

    nba_map = build_name_map(
        nba_players,
        "full_name",
    )

    espn_map = build_name_map(
        espn_players,
        "name",
    )

    matched = []
    nba_unmatched = []
    espn_unmatched = []
    ambiguous = []

    for key, nba_entries in nba_map.items():
        espn_entries = espn_map.get(key, [])

        if len(nba_entries) == 1 and len(espn_entries) == 1:
            matched.append({
                "nba": nba_entries[0],
                "espn": espn_entries[0],
            })

        elif not espn_entries:
            nba_unmatched.extend(nba_entries)

        else:
            ambiguous.append({
                "nba": nba_entries,
                "espn": espn_entries,
            })

    for key, espn_entries in espn_map.items():
        if key not in nba_map:
            espn_unmatched.extend(espn_entries)

    print("\n========== RESULTADOS ==========")

    print("NBA JUGADORES:", len(nba_players))
    print("NBA IDS UNICOS:", len({
        player["id"] for player in nba_players
    }))

    print("ESPN REGISTROS:", len(espn_players))
    print("ESPN IDS UNICOS:", len({
        player["espn_id"]
        for player in espn_players
        if player["espn_id"]
    }))

    print("MATCHES EXACTOS NORMALIZADOS:", len(matched))
    print("NBA SIN MATCH EN ESPN:", len(nba_unmatched))
    print("ESPN SIN MATCH EN NBA:", len(espn_unmatched))
    print("CASOS AMBIGUOS:", len(ambiguous))

    print("\n========== NBA SIN MATCH ==========")

    for player in nba_unmatched:
        print(
            player["id"],
            "|",
            player["full_name"],
        )

    print("\n========== ESPN SIN MATCH ==========")

    for player in espn_unmatched:
        print(
            player["name"],
            "|",
            player["team"],
            "| ESPN ID:",
            player["espn_id"],
        )

    print("\n========== CASOS AMBIGUOS ==========")

    for case in ambiguous:
        nba_names = [
            player["full_name"]
            for player in case["nba"]
        ]

        espn_names = [
            f"{player['name']} ({player['team']})"
            for player in case["espn"]
        ]

        print("NBA:", nba_names)
        print("ESPN:", espn_names)

    print("\n========== FIN DE AUDITORIA ==========")


if __name__ == "__main__":
    main()
