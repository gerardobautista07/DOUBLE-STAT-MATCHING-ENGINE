"""Optional sports inputs; never overwrite the existing DD history."""
import re
from data.history_batch import parse_boxscore

SCHEMA = """
CREATE TABLE IF NOT EXISTS sports_game_stats (
    espn_player_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    pts INTEGER NOT NULL CHECK(pts>=0),
    reb INTEGER NOT NULL CHECK(reb>=0),
    ast INTEGER NOT NULL CHECK(ast>=0),
    minutes_seconds INTEGER CHECK(minutes_seconds>=0),
    starter INTEGER CHECK(starter IN (0,1)),
    PRIMARY KEY(espn_player_id,event_id),
    FOREIGN KEY(espn_player_id,event_id)
        REFERENCES player_games(espn_player_id,event_id)
)
"""


def parse_minutes(value):
    """ESPN integer minutes or M:SS; missing stays unknown."""
    if value is None or str(value).strip() in ("", "--", "-"):
        return None
    value = str(value).strip()
    if re.fullmatch(r"[0-9]+", value):
        return int(value) * 60
    if re.fullmatch(r"[0-9]+:[0-5][0-9]", value):
        minutes, seconds = map(int, value.split(":"))
        return minutes * 60 + seconds
    raise ValueError("Unsupported minutes format")


def extract_stats(payload, expected, active_ids):
    records, _ = parse_boxscore(payload, expected, active_ids)
    played = {r["espn_player_id"]: r for r in records}
    result = []
    for team in payload["boxscore"]["players"]:
        group = next(g for g in team["statistics"]
                     if all(k in g.get("labels", []) for k in ("PTS","REB","AST")))
        labels = group["labels"]
        if labels.count("MIN") > 1:
            raise ValueError("Ambiguous minutes column")
        for row in group["athletes"]:
            aid = str(row["athlete"]["id"])
            if aid not in played:
                continue
            values = row["stats"]
            counts = [int(values[labels.index(k)]) for k in ("PTS","REB","AST")]
            minutes = parse_minutes(values[labels.index("MIN")]) if "MIN" in labels else None
            starter = row.get("starter")
            result.append((aid, expected["event_id"], *counts, minutes,
                           int(starter) if type(starter) is bool else None))
    return result


def persist_stats(db, rows, *, observations=()):
    """Only attach to existing matching observations; conflicts roll back."""
    # A verified five-category DD may be negative under the three-category rule.
    historical = {(r["espn_player_id"],r["event_id"]):r["dd"] for r in observations}
    with db:
        db.execute(SCHEMA)
        for row in rows:
            aid, event, pts, reb, ast, minutes, starter = row
            original = db.execute(
                "SELECT dd FROM player_games WHERE espn_player_id=? AND event_id=?",
                (aid,event)).fetchone()
            sports = int(sum(x>=10 for x in (pts,reb,ast))>=2)
            expected = historical.get((aid,event),sports)
            if original is None or original[0] != expected or sports > expected:
                raise ValueError("Missing or conflicting original DD observation")
            previous = db.execute(
                "SELECT * FROM sports_game_stats WHERE espn_player_id=? AND event_id=?",
                (aid,event)).fetchone()
            if previous is not None and tuple(previous) != tuple(row):
                raise ValueError("Conflicting sports observation")
            if previous is None:
                db.execute("INSERT INTO sports_game_stats VALUES (?,?,?,?,?,?,?)", row)
