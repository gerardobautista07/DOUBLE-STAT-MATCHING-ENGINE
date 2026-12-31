"""Read-only NBA CDN contrast against prior-day ESPN appearances."""

from collections import Counter
import json
from pathlib import Path
import requests
from data.history_store import connect_history
from sports_probability.cdn_reference import fetch_boxscore, player_evidence
from data.nba_archive import dd

SCHEDULE = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"


def compare(db, snapshot, cutoff):
    from nba_api.stats.static.teams import get_teams

    codes = {t["abbreviation"]: t["id"] for t in get_teams()}
    teams = {
        tid: codes.get(code) for tid, code in db.execute("SELECT id,code FROM dd_team")
    }
    games = {}
    issues = {}
    try:
        response = requests.get(SCHEDULE, timeout=15)
        response.raise_for_status()
        for day in response.json()["leagueSchedule"]["gameDates"]:
            for g in day["games"]:
                if g["gameCode"][:8] == cutoff.replace("-", "") and g[
                    "gameId"
                ].startswith(("002", "004")):
                    games[g["gameId"]] = cutoff
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        issues["schedule"] = str(exc)[:200]
    # Previously verified IDs also allow a check if the schedule is unavailable.
    for gid, day in db.execute(
        """SELECT DISTINCT a.nba_game,g.game_date FROM nba_dd_check a
        JOIN player_games g ON g.event_id=a.event AND g.espn_player_id=a.athlete
        WHERE a.matched=1 AND g.game_date<=? ORDER BY g.game_date DESC LIMIT 15""",
        (cutoff,),
    ):
        if day == cutoff or not games:
            games[gid] = day
    counts = Counter()
    conflicts = []
    for gid, day in games.items():
        try:
            box = fetch_boxscore(gid)
            game = box["game"]
            if (
                game["gameId"] != gid
                or game["gameStatus"] != 3
                or game["gameCode"][:8] != day.replace("-", "")
            ):
                raise ValueError("Wrong match or not final")
            for side in ("homeTeam", "awayTeam"):
                for p in game[side]["players"]:
                    n = p["personId"]
                    evidence = player_evidence(box, game_id=gid, nba_player_id=n)
                    if not evidence:
                        continue
                    row = db.execute(
                        """SELECT s.team_id,s.opponent_id,s.location,s.dd,g.dd,s.event_id
                        FROM active_inventory a JOIN sports_dd s USING(espn_player_id)
                        JOIN effective_player_games g USING(espn_player_id,event_id)
                        WHERE a.snapshot_date=? AND a.nba_player_id=? AND a.identity_status='VERIFIED'
                        AND s.game_date=?""",
                        (snapshot, n, day),
                    ).fetchone()
                    if not row or row[3] is None:
                        counts["unmatched"] += 1
                        continue
                    actual = (teams[row[0]], teams[row[1]], row[2], row[3], row[4])
                    expected = (
                        evidence["team_id"],
                        evidence["opponent_id"],
                        evidence["location"],
                        evidence["dd"],
                        dd(p["statistics"]),
                    )
                    if actual == expected:
                        counts["matched"] += 1
                    else:
                        conflicts.append([gid, n, row[5], actual, expected])
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            issues[gid] = str(exc)[:200]
            if getattr(getattr(exc, "response", None), "status_code", None) in (
                403,
                429,
            ):
                break
    return dict(
        schedule=SCHEDULE,
        games=games,
        counts=counts,
        conflicts=conflicts,
        issues=issues,
    )


if __name__ == "__main__":
    coverage = json.loads(Path("informes/cobertura.json").read_text())
    with connect_history(".career/history.sqlite") as db:
        result = compare(db, coverage["snapshot"], coverage["cutoff"])
    Path("informes/cdn.json").write_text(json.dumps(result, indent=2))
    print(result["counts"], result["issues"])
