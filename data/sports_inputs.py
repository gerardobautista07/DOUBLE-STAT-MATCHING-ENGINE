"""Importación local incremental. La fecha de archivo no acredita disponibilidad prepartido."""

import csv
from pathlib import Path
from data.history_store import connect_history
from sports_probability.boxscore_stats import SCHEMA

VIEW = """CREATE VIEW IF NOT EXISTS sports_dd AS
SELECT g.espn_player_id,g.event_id,g.game_date,g.season_end,g.season_type,
       g.location,g.team_id,g.opponent_id,g.source,
       COALESCE(b.pts,s.pts) pts,COALESCE(b.reb,s.reb) reb,COALESCE(b.ast,s.ast) ast,
       CASE WHEN b.pid IS NULL THEN s.minutes_seconds END minutes_seconds,
       CASE WHEN b.pid IS NULL THEN s.starter END starter,
       COALESCE(b.source,g.source) label_source,
       CASE WHEN b.pid IS NOT NULL THEN ((b.pts>=10)+(b.reb>=10)+(b.ast>=10)>=2)
       WHEN g.source='ESPN_BOXSCORE'
       THEN ((s.pts>=10)+(s.reb>=10)+(s.ast>=10)>=2) END AS dd
FROM effective_player_games g LEFT JOIN sports_game_stats s USING(espn_player_id,event_id)
LEFT JOIN official_review a USING(espn_player_id,event_id)
LEFT JOIN archive_stats b ON b.pid=a.nba_id AND b.gid=a.gid AND b.day=g.game_date"""


def prepare(db):
    db.execute(SCHEMA)
    db.execute("""CREATE TABLE IF NOT EXISTS archive_stats(
       pid INTEGER,gid TEXT,day TEXT,pts INTEGER,reb INTEGER,ast INTEGER,source TEXT,
       PRIMARY KEY(pid,gid))""")
    old = db.execute("SELECT sql FROM sqlite_master WHERE name='sports_dd'").fetchone()
    if old and "label_source" not in old[0]:
        db.execute("DROP VIEW sports_dd")
    db.execute(VIEW)


def attach(db, folder):
    prepare(db)
    db.execute("""CREATE TABLE IF NOT EXISTS sports_files
        (path TEXT PRIMARY KEY,mtime INTEGER, imported_at TEXT)""")
    for path in sorted(Path(folder).glob("[0-9][0-9][0-9][0-9].csv")):
        stamp = path.stat().st_mtime_ns
        year = int(path.stem)
        wanted = {
            (a, e): (team, opp, loc)
            for a, e, team, opp, loc in db.execute(
                """
            SELECT espn_player_id,event_id,team_id,opponent_id,location FROM sports_dd
            WHERE season_end=? AND dd IS NULL AND source='ESPN_BOXSCORE'""",
                (year,),
            )
        }
        if not wanted:
            continue
        rows = {}
        with path.open(encoding="utf-8-sig") as stream:
            for r in csv.DictReader(stream):
                key = r["athlete_id"], r["game_id"]
                if key not in wanted or r["did_not_play"].lower() != "false":
                    continue
                if wanted[key] != (
                    r["team_id"],
                    r["opponent_team_id"],
                    r["home_away"].upper(),
                ):
                    continue
                counts = [r[k] for k in ("points", "rebounds", "assists")]
                if not all(x.isdecimal() for x in counts):
                    continue
                seconds = (
                    None
                    if r["minutes"] in ("", "NA")
                    else round(float(r["minutes"]) * 60)
                )
                row = (
                    *key,
                    *map(int, counts),
                    seconds,
                    {"true": 1, "false": 0}.get(r["starter"].lower()),
                )
                if rows.setdefault(key, row) != row:
                    raise ValueError(f"Duplicate conflict {key}")
        with db:
            db.executemany(
                "INSERT INTO sports_game_stats VALUES (?,?,?,?,?,?,?)", rows.values()
            )
            db.execute(
                "INSERT OR REPLACE INTO sports_files VALUES(?,?,CURRENT_TIMESTAMP)",
                (path.name, stamp),
            )
    return tuple(
        db.execute("SELECT count(*),count(dd),sum(dd) FROM sports_dd").fetchone()
    )


if __name__ == "__main__":
    with connect_history(".career/history.sqlite") as db:
        # The current hoopR season refreshes under live/, not the archive cache.
        print(attach(db, ".career/live"))
        print(attach(db, ".career/box"))

        from data.matchup import preserve
        from datetime import date

        snapshot, cutoff = db.execute(
            "SELECT snapshot,cutoff FROM dd_snapshot ORDER BY snapshot DESC LIMIT 1"
        ).fetchone()
        day = date.fromisoformat(snapshot)
        print("Defensive box source", preserve(db, day.year + (day.month >= 10), cutoff))
