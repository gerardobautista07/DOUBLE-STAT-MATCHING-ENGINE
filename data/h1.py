"""Reproducible dual-definition queries. Compare complete appearance sets before filtering."""

import csv
import json
from datetime import date
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from data.history_sources import nba_page
from data.nba_archive import load_archive, dd, FIELDS, BOX, SOURCE, schedule
from data.history_store import connect_history

PLAYERS = {"1629675": "Naz Reid", "201572": "Brook Lopez"}
CUTOFF = "2026-12-29"
SNAPSHOT = "2026-12-30"


def verify_box(item, folder):
    pid, gid, expected = item
    path = folder / f"{gid}-{pid}.json"
    if path.exists():
        return json.loads(path.read_text())
    try:
        game = nba_page(f"game/{gid}/box-score")["game"]
        if game["gameStatus"] != 3 or game["gameId"] != gid:
            raise ValueError("not final or wrong event")
        side = expected[3].lower()
        other = "home" if side == "away" else "away"
        (p,) = [p for p in game[side + "Team"]["players"] if str(p["personId"]) == pid]
        stats = p["statistics"]
        if (
            str(p.get("played")) == "0"
            or not stats.get("minutes")
            or p.get("comment", "").startswith(("DNP", "DND", "NWT"))
        ):
            raise ValueError("appearance not confirmed")
        result = [
            date.fromisoformat(game["gameCode"][:8]).isoformat(),
            game[side + "TeamId"],
            game[other + "TeamId"],
            side.upper(),
            dd(stats),
            int(sum(float(stats[k]) >= 10 for k in FIELDS[:3]) >= 2),
        ]
        path.write_text(json.dumps(result))
        return result
    except Exception as exc:
        return {"error": str(exc)[:150]}


def in_scope(pid, r):
    day = date.fromisoformat(r[0])
    if pid == "1629675":
        return day >= date(2026, 10, 1) or day.weekday() == 3
    return r[2] == 1610612750


def complete_teams(archive, fixtures):
    """Some 2021-22 player rows lack team IDs. Link by NBA game ID and civil date."""
    by_id = {gid: (day, home, away) for (day, home, away), gid in fixtures.items()}
    for games in archive.values():
        for gid, line in games.items():
            if gid not in by_id:
                continue
            day, home, away = by_id[gid]
            team, opp = (home, away) if line[3] == "HOME" else (away, home)
            if day != line[0] or line[1] not in (0, team) or line[2] not in (0, opp):
                raise ValueError(f"Conflicting NBA game metadata {gid}")
            games[gid] = (day, team, opp, *line[3:])


def official(archive, folder):
    folder.mkdir(exist_ok=True, parents=True)
    jobs = [
        (pid, gid, r)
        for pid, games in archive.items()
        for gid, r in games.items()
        if in_scope(pid, r)
    ]
    with ThreadPoolExecutor(4) as pool:
        return {
            (pid, gid): result
            for (pid, gid, _), result in zip(
                jobs, pool.map(lambda job: verify_box(job, folder), jobs)
            )
        }


def summary(rows, verified):
    out = {"gp": len(rows), "verified": verified}
    for key in ("dd5", "dd3"):
        complete = all(r[key] in (0, 1) for r in rows)
        out[key] = sum(r[key] for r in rows) if complete else None
        out[key + "_dates"] = (
            [r["day"] for r in rows if r[key] == 1] if complete else None
        )
    if not rows and not verified:
        out.update(gp=None, dd5=None, dd3=None, dd5_dates=None, dd3_dates=None)
    return out


def queries(pid, rows, verified):
    groups = {}
    for phase in ("REGULAR", "PLAYOFFS"):
        games = [r for r in rows if r["phase"] == phase]
        if pid == "1629675":
            thu = [r for r in games if date.fromisoformat(r["day"]).weekday() == 3]
            groups["career_thursday_" + phase] = summary(thu, verified)
            if phase == "REGULAR":
                groups["season_regular"] = summary(
                    [r for r in games if r["year"] == 2027], verified
                )
                groups["season_thursday_regular"] = summary(
                    [r for r in thu if r["year"] == 2027], verified
                )
        else:
            groups["career_MIN_" + phase] = summary(
                [r for r in games if r["opponent"] == "MIN"], verified
            )
    return groups


def run(db, archive, boxes):
    from nba_api.stats.static.teams import get_teams
    from collections import Counter

    team_ids = {t["abbreviation"]: t["id"] for t in get_teams()}
    results = {}
    selected = []
    for pid, name in PLAYERS.items():
        context, status, debut = db.execute(
            """SELECT context,status,debut FROM dd_snapshot
          WHERE snapshot=? AND cutoff=? AND candidate_key=?""",
            (SNAPSHOT, CUTOFF, "NBA:" + pid),
        ).fetchone()
        p = json.loads(context)
        if (
            str(p["nba_player_id"]) != pid
            or p["identity_status"] != "VERIFIED"
            or p["full_name"] != name
        ):
            raise ValueError("Unverified identity")
        aid = p["espn_player_id"]
        rows = [
            dict(r)
            for r in db.execute(
                """SELECT g.game_date day,g.season_end year,g.season_type phase,
          t.code team,o.code opponent,g.location side,g.dd dd5,s.dd dd3,g.event_id espn_event,s.label_source
          FROM player_games g JOIN dd_team t ON t.id=g.team_id JOIN dd_team o ON o.id=g.opponent_id
          LEFT JOIN sports_dd s USING(espn_player_id,event_id)
          WHERE g.espn_player_id=? AND g.game_date<=? ORDER BY g.game_date""",
                (aid, CUTOFF),
            )
        ]
        counts = Counter((r["year"], r["phase"]) for r in rows)
        expected = {
            (y, phase): n
            for y, phase, n in db.execute(
                """SELECT season_end,season_type,expected_games FROM season_coverage
          WHERE espn_player_id=? AND cutoff=? AND status='COUNT_RECONCILED'
          AND observed_games=expected_games""",
                (aid, CUTOFF),
            )
        }
        reference = archive.get(pid, {})
        by_day = {v[0]: (gid, v) for gid, v in reference.items()}
        verified = bool(
            rows
            and counts == expected
            and status in ("COUNT_RECONCILED", "CERTIFIED")
            and len(rows)
            == len(reference)
            == len(by_day)
            == len({r["day"] for r in rows})
            and rows[0]["day"] == debut
        )
        matched = 0
        for r in rows:
            day = r["day"]
            gid, v = by_day.get(day, (None, None))
            line = (
                day,
                team_ids[r["team"]],
                team_ids[r["opponent"]],
                r["side"],
                r["dd5"],
                r["dd3"],
            )
            phase_code = {"REGULAR": "002", "PLAYOFFS": "004"}[r["phase"]]
            ok = bool(
                v == line
                and r["label_source"] == "ESPN_BOXSCORE"
                and gid.startswith(phase_code)
                and int(gid[3:5]) == (r["year"] - 1) % 100
            )
            matched += int(ok)
            verified = verified and ok
            if not in_scope(pid, line):
                continue
            box = boxes.get((pid, gid))
            final = (
                "UNAVAILABLE"
                if not isinstance(box, list)
                else "MATCH" if tuple(box) == line else "DISCREPANCY"
            )
            if final == "DISCREPANCY":
                verified = False
            selected.append(
                dict(
                    player=name,
                    nba_id=pid,
                    espn_id=aid,
                    **r,
                    thursday=date.fromisoformat(day).weekday() == 3,
                    nba_game=gid,
                    archive_match=ok,
                    nba_box=final,
                    nba_url=BOX.format(gid) if gid else None,
                    espn_url="https://www.espn.com/nba/boxscore/_/gameId/"
                    + r["espn_event"],
                )
            )
        results[name] = dict(
            coverage=status,
            debut=debut,
            first_season_end=p["first_year"],
            appearances=len(rows),
            matched=matched,
            archive_games=len(reference),
            queries=queries(pid, rows, verified),
        )
    return results, selected


if __name__ == "__main__":
    root = Path(".career")
    archive = load_archive(
        root / "PlayerStatistics.csv", set(PLAYERS), CUTOFF, dual=True
    )
    complete_teams(archive, schedule(root / "Games.csv", CUTOFF))
    boxes = official(archive, root / "h1")
    with connect_history(root / "history.sqlite") as db:
        results, rows = run(db, archive, boxes)
    with open("reports/H1-games.csv", "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = dict(
        cutoff_et=CUTOFF,
        snapshot=SNAPSHOT,
        season="2026-27",
        definitions={
            "dd5": "2+ of PTS REB AST STL BLK >=10",
            "dd3": "2+ of PTS REB AST >=10",
        },
        source=SOURCE,
        players=results,
        official_errors={
            gid: r["error"] for (_, gid), r in boxes.items() if isinstance(r, dict)
        },
    )
    Path("reports/H1.json").write_text(json.dumps(report, indent=2) + "\n")
