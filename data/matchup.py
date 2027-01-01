"""Join full hoopR boxes to the SQLite fixture history, after scoring."""

import csv
import gzip
import hashlib
import io
from collections import defaultdict, deque
from datetime import date, timedelta
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from engine.outlook import BOX, CUP, boxes
from sports_probability.opponent_context import aggregate
from sports_probability.positional_matchup import position_group
from sports_probability.efficiency_context import (
    defensive_possessions,
    defensive_rating,
)


def role(history):
    if len(history) != 10 or None in history or sum(history) == 5:
        return None
    return "starter" if sum(history) > 5 else "reserve"


def box(rows, day, teams, phase):
    sides = defaultdict(list)
    seen = set()
    scores = {}
    for r in rows:
        tid = r["team_id"]
        opponent = r["opponent_team_id"]
        if (
            r["game_date"] != day
            or r["season_type"] != phase
            or tid == opponent
            or {tid, opponent} != set(teams)
            or teams[tid] != r["home_away"].upper()
        ):
            raise ValueError("fixture")
        if r["did_not_play"].lower() == "true":
            continue
        pid = r["athlete_id"]
        if not pid or pid in seen or r["did_not_play"].lower() != "false":
            raise ValueError("appearance")
        seen.add(pid)
        for team, field in ((tid, "team_score"), (opponent, "opponent_team_score")):
            score = int(r[field])
            if scores.setdefault(team, score) != score:
                raise ValueError("score")
        item = dict(
            pid=pid,
            pts=int(r["points"]),
            reb=int(r["rebounds"]),
            ast=int(r["assists"]),
            position=position_group(r["athlete_position_abbreviation"]),
            start={"true": 1, "false": 0}.get(r["starter"].lower()),
        )
        if min(item[k] for k in ("pts", "reb", "ast")) < 0:
            raise ValueError("negative")
        for k, field in zip(
            ("fga", "fta", "oreb", "tov"),
            (
                "field_goals_attempted",
                "free_throws_attempted",
                "offensive_rebounds",
                "turnovers",
            ),
        ):
            val = r.get(field) or ""
            item[k] = int(val) if val.isdecimal() else None
        item["minutes"] = float(r.get("minutes") or "nan")
        sides[tid].append(item)
    if (
        len(sides) != 2
        or len(set(scores.values())) != 2
        or any(
            len(rs) < 5 or sum(r["pts"] for r in rs) != scores[t]
            for t, rs in sides.items()
        )
    ):
        raise ValueError("incomplete box")
    try:
        possessions = defensive_possessions(sides.values())
    except (ValueError, TypeError):
        possessions = None
    return sides, possessions


def summarize(games, field=None, value=None):
    if field and not value:
        return None
    groups = [
        [r for r in game.get("rows", []) if not field or r[field] == value]
        for game in games
    ]
    rows = [r for group in groups for r in group]
    n = sum(bool(group) for group in groups)
    if not n:
        return None
    players, dd, pts, reb, ast = aggregate(rows)
    return dict(
        games=n,
        appearances=players,
        dd=dd,
        dd_per_appearance=dd / players,
        per_game=dict(reb=reb / n, ast=ast / n, pts=pts / n, dd=dd / n),
        per_appearance=dict(reb=reb / players, ast=ast / players, pts=pts / players),
    )


def window(games, position, proxy, venue):
    return dict(
        events=len(games),
        first=games[0]["day"] if games else None,
        last=games[-1]["day"] if games else None,
        overall=summarize(games),
        same_location=summarize([g for g in games if g["location"] == venue]),
        position=summarize(games, "position", position),
        role=summarize(games, "role", proxy),
        **defensive_rating(games),
    )


def preserve(db, year, cutoff, root=Path(".career")):
    """Retain the complete current-season source even on a warm history import."""
    db.execute("""CREATE TABLE IF NOT EXISTS matchup_source(
        season INTEGER PRIMARY KEY,cutoff TEXT,sha TEXT,content BLOB)""")
    saved = db.execute(
        "SELECT cutoff,sha FROM matchup_source WHERE season=?", (year,)
    ).fetchone()
    if saved and saved[0] >= cutoff:
        return saved[1]
    path = root / "live" / f"{year}.csv"
    try:
        if not path.exists():
            path = boxes(year, True)
        raw = path.read_bytes()
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not {
            "athlete_position_abbreviation",
            "game_date",
            "team_score",
            "game_id",
        }.issubset(rows.fieldnames or []):
            raise ValueError("Invalid box header")
        last = max(
            r["game_date"]
            for r in rows
            if r["season"] == str(year) and r["game_date"] <= cutoff
        )
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        print("Missing matchup source", type(exc).__name__)
        return None
    if saved and last < saved[0]:
        return saved[1]
    sha = hashlib.sha256(raw).hexdigest()
    with db:
        db.execute(
            "INSERT OR REPLACE INTO matchup_source VALUES (?,?,?,?)",
            (year, last, sha, gzip.compress(raw, mtime=0)),
        )
    return sha


def season(db, root, year, kind, cutoff):
    fixtures = defaultdict(dict)
    invalid = set()
    for day, gid, team, opp, loc in db.execute(
        """SELECT DISTINCT game_date,event_id,team_id,opponent_id,location
        FROM effective_player_games WHERE season_end=? AND season_type=? AND game_date<=?
        ORDER BY game_date,event_id""",
        (year, kind, cutoff),
    ):
        if day not in CUP:
            teams = fixtures[day, gid]
            if (
                team == opp
                or loc not in ("HOME", "AWAY")
                or teams.get(team, loc) != loc
                or teams.get(opp) == loc
            ):
                invalid.add(gid)
            teams[team] = loc
            teams[opp] = "HOME" if loc == "AWAY" else "AWAY"
    raw = defaultdict(list)
    path = root / "live" / f"{year}.csv"
    if not path.exists():
        path = root / "box" / f"{year}.csv"
    error = None
    saved = None
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='matchup_source'"
    ).fetchone():
        saved = db.execute(
            "SELECT sha,content FROM matchup_source WHERE season=?", (year,)
        ).fetchone()
    try:
        if saved:
            content = gzip.decompress(saved[1])
            if hashlib.sha256(content).hexdigest() != saved[0]:
                raise OSError("Damaged matchup source")
            stream = io.StringIO(content.decode("utf-8-sig"))
        else:
            stream = path.open(encoding="utf-8-sig", newline="")
        with stream as f:
            for r in csv.DictReader(f):
                if (
                    r["season"] == str(year)
                    and (r["game_date"], r["game_id"]) in fixtures
                ):
                    raw[r["game_id"]].append(r)
    except (OSError, KeyError, csv.Error, UnicodeError, EOFError) as exc:
        raw.clear()
        error = type(exc).__name__
    history = defaultdict(lambda: deque(maxlen=10))
    defense = defaultdict(list)
    for day, batch in groupby(fixtures, key=lambda k: k[0]):
        updates = []
        for key in batch:
            teams = fixtures[key]
            gid = key[1]
            try:
                if (
                    gid in invalid
                    or len(teams) != 2
                    or sorted(teams.values()) != ["AWAY", "HOME"]
                ):
                    raise ValueError("inconsistent teams")
                sides, poss = box(
                    raw[gid], day, teams, {"REGULAR": "2", "PLAYOFFS": "3"}[kind]
                )
            except (KeyError, ValueError, TypeError, AttributeError):
                sides = {}
            for team, loc in teams.items():
                item = dict(day=day, id=gid, location=loc)
                defense[team].append(item)
                if not sides:
                    continue
                rows = next(v for k, v in sides.items() if k != team)
                for r in rows:
                    r["role"] = role(history[r["pid"]])
                    updates.append((r["pid"], r["start"]))
                item.update(
                    rows=rows, possessions=poss, pts=sum(r["pts"] for r in rows)
                )
        for pid, start in updates:
            history[pid].append(start)
    return (
        defense,
        history,
        error,
        {gid for _, gid in fixtures},
        saved[0] if saved else None,
    )


def reader(db, snapshot, root=Path(".career")):
    load = lru_cache(maxsize=4)(lambda *args: season(db, root, *args))

    def lookup(p):
        g = p.get("next_game") or {}
        if not all(
            g.get(k)
            for k in (
                "game_id",
                "game_date",
                "opponent_id",
                "season_end",
                "season_type",
                "location",
            )
        ) or not p.get("cutoff"):
            return None
        cutoff = min(
            p["cutoff"],
            (
                date.fromisoformat(min(snapshot, g["game_date"])) - timedelta(days=1)
            ).isoformat(),
        )
        year, kind = g["season_end"], g["season_type"]
        defense, history, error, played, sha = load(year, kind, cutoff)
        if g["game_id"] in played:
            return None
        games = [x for x in defense[g["opponent_id"]] if x["id"] != g["game_id"]]
        verified = (
            p.get("identity_status") == "VERIFIED"
            and p.get("espn_team_id") == g.get("team_id")
            and p.get("espn_player_id")
            and g.get("team_id")
        )
        label = p.get("roster_position") if verified else None
        pos = position_group(label)
        prior = history[p["espn_player_id"]] if verified else []
        proxy = role(prior)
        venue = {"HOME": "AWAY", "AWAY": "HOME"}.get(g["location"])
        return dict(
            cutoff=cutoff,
            season_end=year,
            phase=kind,
            defender=g["opponent_id"],
            defender_location=venue,
            source=BOX.format(year),
            source_error=error,
            source_sha256=sha,
            roster_date=snapshot,
            roster_source=(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{g['team_id']}/roster"
                if label
                else None
            ),
            roster_position=label,
            position_group=pos,
            inferred_role=proxy,
            prior_appearances=len(prior),
            starts=sum(prior) if prior and None not in prior else None,
            events=[x["id"] for x in games],
            missing=[x["id"] for x in games if "rows" not in x],
            windows={
                str(n or "season"): window(games[-n:], pos, proxy, venue)
                for n in (5, 10, 20, 0)
            },
        )

    return lookup


def group(status):
    return {"Available": "disponible", "Out": "descartado"}.get(status, "sin_confirmar")


def columns(context):
    ctx = context or {}
    result = dict(
        posicion_ESPN=ctx.get("roster_position"),
        rol_inferido=ctx.get("inferred_role"),
        localia_rival=ctx.get("defender_location"),
        fuente_defensa=ctx.get("source"),
        fuente_posicion=ctx.get("roster_source"),
        corte_defensa=ctx.get("cutoff"),
    )
    for key in ("5", "10", "20", "season"):
        w = ctx.get("windows", {}).get(key, {})
        result.update(
            {
                f"{k}_{key}": w.get(k)
                for k in (
                    "events",
                    "first",
                    "last",
                    "estimated_pts_per100",
                    "efficiency_games",
                )
            }
        )
        for name in ("overall", "position", "role", "same_location"):
            bucket = w.get(name) or {}
            rate = (
                "per_game" if name in ("overall", "same_location") else "per_appearance"
            )
            metrics = {
                k: bucket.get(k)
                for k in ("games", "appearances", "dd", "dd_per_appearance")
            }
            for stat in ("reb", "ast", "pts"):
                metrics[f"{stat}_{rate}"] = bucket.get(rate, {}).get(stat)
            result.update({f"{name}_{k}_{key}": v for k, v in metrics.items()})
    return result
