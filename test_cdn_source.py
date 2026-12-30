
import requests


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def main():
    response = requests.get(
        f"{BASE_URL}/teams",
        timeout=30,
    )
    response.raise_for_status()

    groups = response.json()["sports"][0]["leagues"][0]["teams"]

    total_players = 0
    total_teams = 0

    for item in groups:
        team = item["team"]
        team_id = team["id"]
        abbreviation = team["abbreviation"].upper()
        name = team["displayName"]

        roster_response = requests.get(
            f"{BASE_URL}/teams/{team_id}/roster",
            timeout=30,
        )
        roster_response.raise_for_status()

        athletes = roster_response.json().get("athletes", [])

        total_teams += 1
        total_players += len(athletes)

        print(
            abbreviation,
            "|",
            name,
            "| JUGADORES:",
            len(athletes),
        )

    print("\nTOTAL EQUIPOS:", total_teams)
    print("TOTAL JUGADORES:", total_players)


if __name__ == "__main__":
    main()
