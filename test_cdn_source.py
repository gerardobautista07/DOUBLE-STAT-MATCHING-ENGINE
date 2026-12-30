
import re
import unicodedata
import requests

from collections import Counter
from nba_api.stats.static import players


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def normalize_name(name):
    name = unicodedata.normalize("NFKD", str(name).casefold())
    name = "".join(
        char for char in name
        if not unicodedata.combining(char)
    )
    name = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", name)
    return re.sub(r"[^a-z0-9]", "", name)


def main():
    nba_players = players.get_active_players()
    nba_map = {
        normalize_name(player["full_name"]): player
        for player in nba_players
    }

    response = requests.get(
        f"{BASE_URL}/teams",
        timeout=30,
    )
    response.raise_for_status()

    teams = response.json()["sports"][0]["leagues"][0]["teams"]

    matched_by_team = Counter()
    matched_names = {}

    for item in teams:
        team = item["team"]
        team_id = str(team["id"])
        team_name = team["displayName"]
        abbreviation = team["abbreviation"]

        roster_response = requests.get(
            f"{BASE_URL}/teams/{team_id}/roster",
            timeout=30,
        )
        roster_response.raise_for_status()

        athletes = roster_response.json().get("athletes", [])

        for athlete in athletes:
            name = athlete.get("fullName") or athlete.get("displayName")

            if not name:
                continue

            key = normalize_name(name)

            if key in nba_map:
                matched_by_team[team_name] += 1
                matched_names.setdefault(team_name, []).append(name)

    print("\n========== DISTRIBUCION POR EQUIPO ==========")

    for item in sorted(
        teams,
        key=lambda x: x["team"]["displayName"],
    ):
        team = item["team"]
        name = team["displayName"]
        abbreviation = team["abbreviation"]
        count = matched_by_team[name]

        print(
            f"{abbreviation:5} | "
            f"{count:2} jugadores | "
            f"{name}"
        )

    counts = list(matched_by_team.values())

    print("\n========== VALIDACION ==========")
    print("EQUIPOS CONSULTADOS:", len(teams))
    print("EQUIPOS CON COINCIDENCIAS:", len(counts))
    print("EQUIPOS SIN COINCIDENCIAS:", [
        item["team"]["displayName"]
        for item in teams
        if matched_by_team[item["team"]["displayName"]] == 0
    ])
    print("TOTAL DE COINCIDENCIAS:", sum(counts))
    print("PROMEDIO POR EQUIPO:", round(sum(counts) / 30, 2))
    print("MINIMO POR EQUIPO:", min(counts) if counts else 0)
    print("MAXIMO POR EQUIPO:", max(counts) if counts else 0)

    print("\n========== FIN ==========")


if __name__ == "__main__":
    main()
