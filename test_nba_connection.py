
from nba_api.live.nba.endpoints import boxscore

import requests


GAME_ID = "0022600462"

ESPN_BASE_URL = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)

REQUEST_TIMEOUT = 30

HISTORICAL_DATES = (
    "20031029",
    "20161025",
    "20201222",
    "20241022",
    "20261229",
)


def fetch_espn_json(endpoint, params=None):
    response = requests.get(
        f"{ESPN_BASE_URL}/{endpoint}",
        params=params,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    data = response.json()

    if not isinstance(data, dict):
        raise RuntimeError("Respuesta ESPN invalida.")

    return data


def check_nba_cdn():
    print("\n========== NBA CDN ==========")
    print("Game ID:", GAME_ID)

    response = boxscore.BoxScore(GAME_ID)
    game = response.game.get_dict()

    if str(game.get("gameStatus")) != "3":
        raise RuntimeError(
            "El partido CDN no esta finalizado."
        )

    players = 0
    double_doubles = 0
    seen_ids = set()

    for team_key in ("homeTeam", "awayTeam"):
        team = game[team_key]

        print(
            "\nEquipo:",
            team["teamTricode"],
        )

        for player in team["players"]:
            played = str(
                player.get("played", "")
            ).strip().lower()

            if played not in ("1", "true"):
                continue

            player_id = int(player["personId"])

            if player_id in seen_ids:
                raise RuntimeError(
                    f"Jugador duplicado: {player_id}"
                )

            seen_ids.add(player_id)

            stats = player["statistics"]

            points = int(stats["points"])
            rebounds = int(stats["reboundsTotal"])
            assists = int(stats["assists"])

            dd = sum(
                value >= 10
                for value in (
                    points,
                    rebounds,
                    assists,
                )
            ) >= 2

            players += 1

            if dd:
                double_doubles += 1

                print(
                    f"DD: {player['name']} "
                    f"| NBA ID: {player_id}"
                )

    if players == 0:
        raise RuntimeError(
            "No se recuperaron jugadores participantes."
        )

    print("\nFecha:", game.get("gameEt"))
    print("Jugadores participantes:", players)
    print("Double Doubles:", double_doubles)
    print("Partidos sin DD:", players - double_doubles)
    print("NBA CDN: OK")


def check_espn_date(game_date):
    print("\n========== ESPN ==========")
    print("Fecha consultada:", game_date)

    scoreboard = fetch_espn_json(
        "scoreboard",
        params={
            "dates": game_date,
            "limit": 100,
        },
    )

    events = scoreboard.get("events", [])

    print("Partidos encontrados:", len(events))

    completed = [
        event
        for event in events
        if event.get("status", {})
        .get("type", {})
        .get("completed") is True
    ]

    print("Partidos finalizados:", len(completed))

    if not completed:
        raise RuntimeError(
            "No se encontraron partidos finalizados."
        )

    event = completed[0]
    event_id = str(event["id"])

    print("Partido de prueba:", event.get("name"))
    print("ESPN Game ID:", event_id)

    summary = fetch_espn_json(
        "summary",
        params={"event": event_id},
    )

    box_score = summary.get("boxscore", {})
    teams = box_score.get("players", [])

    if len(teams) != 2:
        raise RuntimeError(
            "Box Score ESPN incompleto."
        )

    players = 0
    double_doubles = 0
    incomplete_rows = 0
    seen_ids = set()

    for team in teams:
        team_data = team.get("team", {})

        print(
            "\nEquipo:",
            team_data.get("displayName"),
        )

        for group in team.get("statistics", []):
            labels = group.get("labels", [])

            if not all(
                field in labels
                for field in ("PTS", "REB", "AST")
            ):
                continue

            positions = {
                field: labels.index(field)
                for field in ("PTS", "REB", "AST")
            }

            for row in group.get("athletes", []):
                if row.get("didNotPlay"):
                    continue

                athlete = row.get("athlete", {})
                player_id = str(
                    athlete.get("id") or ""
                )

                values = row.get("stats", [])

                try:
                    if not player_id:
                        raise ValueError(
                            "ID ausente"
                        )

                    stats = {
                        field: int(values[position])
                        for field, position
                        in positions.items()
                    }

                    if any(
                        value < 0
                        for value in stats.values()
                    ):
                        raise ValueError(
                            "Estadistica negativa"
                        )

                except (
                    ValueError,
                    TypeError,
                    IndexError,
                ):
                    incomplete_rows += 1
                    continue

                if player_id in seen_ids:
                    raise RuntimeError(
                        f"Jugador ESPN duplicado: "
                        f"{player_id}"
                    )

                seen_ids.add(player_id)

                players += 1

                dd = sum(
                    value >= 10
                    for value in stats.values()
                ) >= 2

                if dd:
                    double_doubles += 1

                    print(
                        f"DD: "
                        f"{athlete.get('displayName')} "
                        f"| ESPN ID: {player_id}"
                    )

    print("\nRegistros validos:", players)
    print("Double Doubles:", double_doubles)
    print("Registros sin DD:", players - double_doubles)
    print("Registros incompletos:", incomplete_rows)

    if players == 0:
        raise RuntimeError(
            "No se recuperaron estadisticas individuales."
        )

    if incomplete_rows:
        raise RuntimeError(
            "El Box Score contiene registros incompletos."
        )

    print("ESPN:", game_date, "OK")


def main():
    print("DOUBLE STAT MATCHING ENGINE")
    print("AUDITORIA DE FUENTES HISTORICAS")
    print("Fuentes: NBA CDN + ESPN")

    results = {}

    try:
        check_nba_cdn()
        results["NBA CDN"] = "OK"

    except Exception as error:
        results["NBA CDN"] = f"ERROR: {error}"

    for game_date in HISTORICAL_DATES:
        try:
            check_espn_date(game_date)
            results[f"ESPN {game_date}"] = "OK"

        except Exception as error:
            results[
                f"ESPN {game_date}"
            ] = f"ERROR: {error}"

    print("\n========== RESULTADO FINAL ==========")

    for source, result in results.items():
        print(f"{source}: {result}")

    if any(
        result != "OK"
        for result in results.values()
    ):
        print("\nCOBERTURA PILOTO NO CONFIRMADA")
        raise SystemExit(1)

    print("\nPRUEBAS PILOTO COMPLETADAS")
    print(
        "La cobertura completa de carrera "
        "requiere validacion adicional."
    )


if __name__ == "__main__":
    main()
