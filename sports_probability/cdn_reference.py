"""NBA CDN game evidence; a single boxscore cannot certify season completeness."""
import re
import requests

BASE = "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_"


def fetch_boxscore(game_id):
    if not re.fullmatch(r"00[24][0-9]{7}", game_id):
        raise ValueError("Unsupported NBA game ID")
    response = requests.get(BASE + game_id + ".json", timeout=30)
    response.raise_for_status()
    return response.json()


def player_evidence(payload, *, game_id, nba_player_id):
    if not re.fullmatch(r"00[24][0-9]{7}", game_id):
        raise ValueError("Unsupported NBA game ID")
    game = payload["game"]
    if game["gameId"] != game_id or game["gameStatus"] != 3:
        raise ValueError("Game identity or final status mismatch")
    matches = [(side,p) for side in ("homeTeam","awayTeam")
               for p in game[side]["players"]
               if str(p["personId"]) == str(nba_player_id)]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous player identity")
    side,p = matches[0]
    if str(p["played"]) != "1":
        return None
    stats = p["statistics"]
    values = [stats[k] for k in ("points","reboundsTotal","assists")]
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Invalid player statistics")
    return {"nba_game_id":game_id,"nba_player_id":str(nba_player_id),
            "season_type":"REGULAR" if game_id[2]=="2" else "PLAYOFFS",
            "location":"HOME" if side=="homeTeam" else "AWAY",
            "team_id":game[side]["teamId"],
            "opponent_id":game["awayTeam" if side=="homeTeam" else "homeTeam"]["teamId"],
            "game_time_utc":game["gameTimeUTC"],
            "dd":int(sum(v>=10 for v in values)>=2),
            "source":BASE+game_id+".json","season_complete":False}
