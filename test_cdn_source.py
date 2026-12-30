
import re
import unicodedata
import requests

from collections import defaultdict
from nba_api.stats.static import players


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def normalize_name(name):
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
            f"Se esperaban 30 equipos; recibidos: {len(teams)}"
        )

    records = []
    team_names = set()

    for item in teams:
        team = item["team"]
        team_id = str(team["id"])
        team_name = team["displayName"]
        abbreviation = team["abbreviation"]

        if team_id in team_names:
            raise RuntimeError(
                f"Equipo ESPN duplicado: {team_id}"
            )

        team_names.add(team_id)

        roster_response = requests.get(
            f"{BASE_URL}/teams/{team_id}/roster",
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

            records.append({
                "name": name,
                "normalized_name": normalize_name(name),
                "team_id": team_id,
                "team": team_name,
                "team_abbreviation": abbreviation,
                "espn_id": str(athlete.get("id") or ""),
            })

    return records


def group_by(records, field):
    grouped = defaultdict(list)

    for record in records:
        grouped[record[field]].append(record)

    return grouped


def main():
    print("DESCARGANDO JUGADORES NBA...")
    nba_players = players.get_active_players()

    print("DESCARGANDO ROSTERS ESPN...")
    espn_players = get_espn_players()

    nba_records = []

    for player in nba_players:
        nba_records.append({
            "id": str(player["id"]),
            "name": player["full_name"],
            "normalized_name": normalize_name(
                player["full_name"]
            ),
        })

    nba_map = group_by(
        nba_records,
        "normalized_name",
    )

    espn_map = group_by(
        espn_players,
        "normalized_name",
    )

    espn_id_map = group_by(
        [
            player
            for player in espn_players
            if player["espn_id"]
        ],
        "espn_id",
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

    # Nombres ESPN repetidos en distintos equipos.
    duplicate_names = []

    for key, entries in espn_map.items():
        team_ids = {
            entry["team_id"]
            for entry in entries
        }

        if len(team_ids) > 1:
            duplicate_names.append(entries)

    # IDs ESPN asociados a varios equipos.
    duplicate_ids = []

    for espn_id, entries in espn_id_map.items():
        team_ids = {
            entry["team_id"]
            for entry in entries
        }

        if len(team_ids) > 1:
            duplicate_ids.append(entries)

    # IDs NBA asignados a una sola asociación en este cruce.
    matched_nba_ids = [
        item["nba"]["id"]
        for item in matched
    ]

    duplicate_matched_nba_ids = (
        len(matched_nba_ids)
        - len(set(matched_nba_ids))
    )

    print("\n========== RESUMEN ==========")
    print("EQUIPOS ESPN:", 30)
    print("JUGADORES NBA:", len(nba_records))
    print("IDS NBA UNICOS:", len({
        player["id"] for player in nba_records
    }))
    print("REGISTROS ESPN:", len(espn_players))
    print("IDS ESPN UNICOS:", len({
        player["espn_id"]
        for player in espn_players
        if player["espn_id"]
    }))
    print("COINCIDENCIAS UNICAS:", len(matched))
    print("NBA SIN COINCIDENCIA:", len(nba_unmatched))
    print("ESPN SIN COINCIDENCIA:", len(espn_unmatched))
    print("CASOS AMBIGUOS:", len(ambiguous))

    print("\n========== AUDITORIA DE EQUIPOS ==========")
    print("NOMBRES ESPN EN VARIOS EQUIPOS:", len(duplicate_names))
    print("IDS ESPN EN VARIOS EQUIPOS:", len(duplicate_ids))
    print("IDS NBA DUPLICADOS EN MATCHES:", duplicate_matched_nba_ids)

    print("\n========== NOMBRES EN VARIOS EQUIPOS ==========")

    for entries in duplicate_names:
        print(
            entries[0]["name"],
            "|",
            " / ".join(sorted({
                entry["team"]
                for entry in entries
            })),
        )

    print("\n========== IDS ESPN EN VARIOS EQUIPOS ==========")

    for entries in duplicate_ids:
        print(
            entries[0]["espn_id"],
            "|",
            entries[0]["name"],
            "|",
            " / ".join(sorted({
                entry["team"]
                for entry in entries
            })),
        )

    print("\n========== CASOS AMBIGUOS ==========")

    for case in ambiguous:
        print(
            "NBA:",
            [p["name"] for p in case["nba"]],
        )
        print(
            "ESPN:",
            [
                f"{p['name']} ({p['team']})"
                for p in case["espn"]
            ],
        )

    print("\n========== NBA SIN COINCIDENCIA ==========")

    for player in nba_unmatched:
        print(player["id"], "|", player["name"])

    print("\n========== ESPN SIN COINCIDENCIA ==========")

    for player in espn_unmatched:
        print(
            player["name"],
            "|",
            player["team"],
            "| ID:",
            player["espn_id"],
        )

    print("\n========== FIN DE AUDITORIA ==========")


if __name__ == "__main__":
    main()
