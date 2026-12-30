"""Auditoría dirigida NBA CDN de seis encuentros discrepantes de LeBron (2017-18)."""
from datetime import datetime
import json
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

# IDs NBA y ESPN conservados por separado. Referencias oficiales de NBA.com:
# https://www.nba.com/game/{nba_game_id}/box-score
# Solo se guarda la condición DD de referencia (PTS/REB/AST).
CASES = (
    ("400974800", "0021700049", "2017-10-24", 1610612741, "HOME", 1),
    ("400974828", "0021700077", "2017-10-28", 1610612740, "AWAY", 0),
    ("400975095", "0021700344", "2017-12-04", 1610612741, "AWAY", 0),
    ("400975217", "0021700466", "2017-12-21", 1610612741, "HOME", 0),
    ("400975785", "0021701039", "2018-03-17", 1610612741, "AWAY", 1),
    ("400975877", "0021701131", "2018-03-30", 1610612740, "HOME", 1),
)
NBA_ID = 2544
CLEVELAND = 1610612739
BASE = "https://cdn.nba.com/static/json/liveData/boxscore"


def fetch_boxscore(game_id):
    request = Request(f"{BASE}/boxscore_{game_id}.json",
                      headers={"Accept": "application/json", "User-Agent": "DD-Engine-Pilot/1.0"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def check_game(payload, case):
    espn_id, nba_id, day, opponent, location, expected_dd = case
    game = payload["game"]
    if str(game.get("gameId")) != nba_id or str(game.get("gameStatus")) != "3":
        raise ValueError("Evento NBA incorrecto o no finalizado.")
    timestamp = datetime.fromisoformat(game["gameEt"].replace("Z", "+00:00"))
    if timestamp.tzinfo is None or timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat() != day:
        raise ValueError("Fecha Eastern incompatible.")
    own, rival = ("homeTeam", "awayTeam") if location == "HOME" else ("awayTeam", "homeTeam")
    if int(game[own]["teamId"]) != CLEVELAND or int(game[rival]["teamId"]) != opponent:
        raise ValueError("Equipos o localía incompatibles.")
    players = [row for row in game[own]["players"] if int(row["personId"]) == NBA_ID]
    if len(players) != 1:
        raise ValueError("Jugador ausente o duplicado.")
    player = players[0]
    if str(player.get("played")).strip().lower() not in ("1", "true"):
        raise ValueError("Participación no acreditada.")
    stats = player["statistics"]
    numbers = [stats[key] for key in ("points", "reboundsTotal", "assists")]
    if any(type(value) is not int or value < 0 for value in numbers):
        raise ValueError("Estadística no válida.")
    dd = int(sum(value >= 10 for value in numbers) >= 2)
    if dd != expected_dd:
        raise ValueError(f"CDN contradice la ficha oficial: DD={dd}, referencia={expected_dd}.")
    return {"espn_event_id": espn_id, "nba_game_id": nba_id, "nba_player_id": NBA_ID,
            "game_date": day, "location": location, "dd": dd, "source": "NBA_CDN",
            "reference": f"https://www.nba.com/game/{nba_id}/box-score"}


def main():
    errors = []
    records = []
    for case in CASES:
        try:
            result = check_game(fetch_boxscore(case[1]), case)
            records.append(result)
            print("CDN OK:", json.dumps(result), flush=True)
        except Exception as error:
            errors.append((case[1], str(error)))
            print(f"CDN ERROR: {case[1]} | {error}", flush=True)
        time.sleep(0.6)
    print(f"RESULTADO CDN HISTORICO: {len(records)}/{len(CASES)} verificados; errores={len(errors)}")
    if errors:
        print("No se cambian registros ESPN ni se autoriza importación SQLite.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
