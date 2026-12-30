import requests
from nba_api.live.nba.endpoints import boxscore


BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)


def get_espn_teams():
    response = requests.get(
        f"{BASE_URL}/teams",
        timeout=30,
    )
    response.raise_for_status()

    groups = response.json()["sports"][0]["leagues"][0]["teams"]

    return {
        item["team"]["abbreviation"].upper():
        item["team"]["id"]
        for item in groups
    }


def get_espn_roster(team_id):
    response = requests.get(
        f"{BASE_URL}/teams/{team_id}/roster",
        timeout=30,
    )
    response.raise_for_status()

    return response.json().get("athletes", [])


def main():
    game_id = "0022600462"

    game = boxscore.BoxScore(game_id).game.get_dict()
    espn_teams = get_espn_teams()

    for key in ("homeTeam", "awayTeam"):
        team = game[key]
        tricode = team["teamTricode"].upper()

        print("\nNBA CDN:", tricode, team["teamId"])

        if tricode not in espn_teams:
            raise RuntimeError(
                f"ESPN no reconoce el equipo {tricode}"
            )

        roster = get_espn_roster(espn_teams[tricode])

        espn_names = {
            athlete.get("displayName", "").strip().casefold()
            for athlete in roster
        }

        for player in team.get("players", []):
            name = player.get("name", "").strip()

            status = (
                "COINCIDE"
                if name.casefold() in espn_names
                else "NO ENCONTRADO"
            )

            print(
                player.get("personId"),
                name,
                status,
            )


if __name__ == "__main__":
    main()
