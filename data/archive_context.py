"""Complementos retrospectivos de Games.csv y PlayerStatistics.csv para partidos cotejados."""

import csv
from pathlib import Path
from data.nba_archive import SOURCE, dd
from data.sports_inputs import prepare
from data.history_store import connect_history


def supplement(db, folder):
    from nba_api.stats.static.teams import get_teams

    prepare(db)
    codes = dict(db.execute("SELECT code,id FROM dd_team"))
    mapping = {str(t["id"]): codes.get(t["abbreviation"]) for t in get_teams()}
    wanted = {(str(pid), gid): (day, label) for pid, gid, day, label in db.execute("""
        SELECT a.nba_id,a.gid,a.game_date,a.dd FROM official_review a
        JOIN sports_dd s USING(espn_player_id,event_id)
        WHERE s.dd IS NULL AND a.action!='EXCLUDE'""")}
    with db:
        with (Path(folder) / "Games.csv").open(encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                gid = row["gameId"].zfill(10)
                if gid[:3] in ("002", "004") and row["arenaName"].strip():
                    home, away = mapping.get(row["hometeamId"]), mapping.get(
                        row["awayteamId"]
                    )
                    if home and away:
                        db.execute(
                            "INSERT OR IGNORE INTO arena_fixture VALUES(?,?,?,?)",
                            (row["gameDateTimeEst"][:10], home, away, gid),
                        )
                    db.execute(
                        "INSERT OR IGNORE INTO game_arena VALUES(?,?,?,?)",
                        (
                            gid,
                            row["gameDateTimeEst"][:10],
                            row["arenaName"].strip(),
                            SOURCE,
                        ),
                    )
        if wanted:
            with (Path(folder) / "PlayerStatistics.csv").open(
                encoding="utf-8-sig"
            ) as stream:
                reader = csv.reader(stream)
                header = next(reader)
                for values in reader:
                    key = values[2], values[3].zfill(10)
                    if key not in wanted:
                        continue
                    row = dict(zip(header, values))
                    day, label = wanted[key]
                    if (
                        day != row["gameDateTimeEst"][:10]
                        or not row["numMinutes"]
                        or float(row["numMinutes"]) <= 0
                        or dd(row) != label
                    ):
                        continue
                    stats = tuple(
                        int(float(row[k]))
                        for k in ("points", "reboundsTotal", "assists")
                    )
                    db.execute(
                        "INSERT INTO archive_stats VALUES(?,?,?,?,?,?,?)",
                        (*key, day, *stats, SOURCE),
                    )
    return tuple(db.execute("""SELECT count(*),count(s.dd),sum(s.dd),count(v.name)
        FROM sports_dd s LEFT JOIN official_review a USING(espn_player_id,event_id)
        LEFT JOIN game_arena v ON v.gid=a.gid AND v.day=s.game_date""").fetchone())


if __name__ == "__main__":
    with connect_history(".career/history.sqlite") as db:
        print(supplement(db, ".career"))
