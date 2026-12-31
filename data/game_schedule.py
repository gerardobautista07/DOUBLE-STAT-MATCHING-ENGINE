"""Parse scheduled NBA games without treating completed games as upcoming."""
from datetime import datetime
from zoneinfo import ZoneInfo


def scheduled_contexts(payload):
    result = {}
    for event in payload["events"]:
        season = event["season"]
        competition_type = {2: "REGULAR", 3: "PLAYOFFS"}.get(season["type"])
        if competition_type is None:
            continue
        for game in event["competitions"]:
            if game["status"]["type"]["state"] != "pre":
                continue
            if game["status"]["type"].get("name") != "STATUS_SCHEDULED":
                continue
            day = datetime.fromisoformat(game["date"].replace("Z", "+00:00")).astimezone(
                ZoneInfo("America/New_York")).date().isoformat()
            sides = {item["homeAway"]: item["team"] for item in game["competitors"]}
            if set(sides) != {"home", "away"}:
                raise ValueError("Invalid scheduled competitors.")
            for side, other in (("home", "away"), ("away", "home")):
                team, rival = sides[side], sides[other]
                team_id = str(team["id"])
                row = {"scheduled_at":game["date"], "game_id": str(game["id"]), "game_date": day,
                       "season_end": int(season["year"]), "season_type": competition_type,
                       "location": side.upper(), "team_id": team_id,
                       "opponent_id": str(rival["id"]),
                       "team": team.get("displayName"), "opponent": rival.get("displayName"),
                       "arena": game.get("venue", {}).get("fullName")}
                reason = game.get("reason") or game["status"].get("reason") or game["status"]["type"].get("reason")
                if reason:
                    row["reschedule_reason"] = str(reason)
                for role, source in (("team",team),("opponent",rival)):
                    for suffix, field in (("city","location"),("short","name"),("abbreviation","abbreviation")):
                        value=source.get(field)
                        if isinstance(value,str) and value.strip():
                            row[role+"_"+suffix]=value.strip()
                result.setdefault(team_id, []).append(row)
    return {key: sorted(rows, key=lambda r: (r["game_date"], r["game_id"]))
            for key, rows in result.items()}
