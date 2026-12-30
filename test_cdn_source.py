
import re
import requests

from nba_api.stats.static import players


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def normalize_name(name):
    return re.sub(
        r"[^a-z0-9]",
        "",
        name.casefold(),
    )


def main():
    nba_players = players.get_active_players()

    response = requests.get(
        f"{BASE_URL}/teams",
        timeout=30,
    )
    response.raise_for_status()

    teams = response.json()["sports"][0]["leagues"][0]["teams"]

    espn_players = []

    for item in teams:
        team = item["team"]

        roster_response = requests.get(
            f"{BASE_URL}/teams/{team['id']}/roster",
            timeout=30,
        )
        roster_response.raise_for_status()

        for athlete in roster_response.json().get("athletes", []):
            name = athlete.get("fullName") or athlete.get("displayName")

            if name:
                espn_players.append({
                    "name": name,
                    "team": team["displayName"],
                    "espn_id": athlete.get("id"),
                })

    nba_map = {}
    for player in nba_players:
        key = normalize_name(player["full_name"])
        nba_map.setdefault(key, []).append(player)

    espn_map = {}
    for player in espn_players:
        key = normalize_name(player["name"])
        espn_map.setdefault(key, []).append(player)

    matched = []
    nba_unmatched = []
    ambiguous = []

    for key, nba_entries in nba_map.items():
        espn_entries = espn_map.get(key, [])

        if len(nba_entries) == 1 and len(espn_entries) == 1:
            matched.append((nba_entries[0], espn_entries[0]))
        elif not espn_entries:
            nba_unmatched.extend(nba_entries)
        else:
            ambiguous.append(
                (nba_entries, espn_entries)
            )

    espn_only = [
        entries[0]
        for key, entries in espn_map.items()
        if key not in nba_map
    ]

    print("NBA PLAYERS:", len(nba_players))
    print("ESPN ROSTER RECORDS:", len(espn_players))
    print("MATCHES EXACTOS NORMALIZADOS:", len(matched))
    print("NBA SIN MATCH EN ESPN:", len(nba_unmatched))
    print("CASOS AMBIGUOS:", len(ambiguous))
    print("ESPN SIN MATCH EN NBA:", len(espn_only))

    print("\nNBA SIN MATCH:")
    for player in nba_unmatched[:30]:
        print(player["id"], "|", player["full_name"])

    print("\nCASOS AMBIGUOS:")
    for nba_entries, espn_entries in ambiguous[:20]:
        print(
            [p["full_name"] for p in nba_entries],
            "|",
            [p["name"] for p in espn_entries],
        )

    print("\nESPN SIN MATCH:")
    for player in espn_only[:30]:
        print(player["name"], "|", player["team"])


if __name__ == "__main__":
    main()
