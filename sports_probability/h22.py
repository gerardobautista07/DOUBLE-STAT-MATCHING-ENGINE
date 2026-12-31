"""Preregistered retrospective pace ablations, protocol 387ce8b."""

from collections import defaultdict, deque
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import numpy as np

from data.season_calendar import in_season
from sports_probability import h21
from sports_probability.calibration import metrics
from sports_probability.pace import game_pace

ARMS = {"P": [0], "Q": [1], "E": [2], "PE": [0, 2]}
PAIRS = [(arm, control) for arm in ARMS for control in ("frozen", "control")] + [
    ("PE", "P"),
    ("PE", "E"),
]
FIELDS = (
    "field_goals_attempted",
    "free_throws_attempted",
    "offensive_rebounds",
    "turnovers",
    "minutes",
)
# Play-in and cup finals can be labeled as ordinary games in provider exports.
SPECIAL = {"2020-08-15", "2023-12-09", "2024-12-17", "2025-12-16"}
for year, first in [
    (2021, 18),
    (2022, 12),
    (2023, 11),
    (2024, 16),
    (2025, 15),
    (2026, 14),
]:
    SPECIAL.update(
        f"{year}-{'05' if year==2021 else '04'}-{n}" for n in range(first, first + 4)
    )


def totals(rows):
    teams = defaultdict(list)
    seen = set()
    for r in rows:
        tid, pid = r["team_id"], r["athlete_id"]
        if not tid.isdecimal() or not pid.isdecimal() or pid in seen:
            raise ValueError("Invalid or duplicate athlete")
        seen.add(pid)
        if r["did_not_play"].lower() == "true":
            continue
        if r["did_not_play"].lower() != "false":
            raise ValueError("Ambiguous appearance")
        values = tuple(float(r[k]) for k in FIELDS)
        if any(v < 0 or not np.isfinite(v) for v in values) or not all(
            v.is_integer() for v in values[:4]
        ):
            raise ValueError("Invalid counts")
        teams[tid].append(values)
    if len(teams) != 2 or any(len(t) < 5 for t in teams.values()):
        raise ValueError("Incomplete teams")
    if any(set(teams) != {r["team_id"], r["opponent_team_id"]} for r in rows):
        raise ValueError("Conflicting opponents")
    inputs = [
        dict(
            complete=True,
            **dict(
                zip(("fga", "fta", "oreb", "tov", "player_minutes"), map(sum, zip(*t)))
            ),
        )
        for t in teams.values()
    ]
    result = game_pace(inputs)
    return tuple(sorted(teams)), (result["pace48"], result["possessions"])


def archive(folder, audit):
    events = defaultdict(list)
    for year in range(2004, 2027):
        path = folder / f"{year}.csv"
        audit["sha256"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        games = defaultdict(list)
        with path.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                kind = {"2": "REGULAR", "3": "PLAYOFFS"}.get(r["season_type"])
                day = r["game_date"]
                if not kind or day >= h21.CUTS[-1] or day in SPECIAL:
                    continue
                games[r["game_id"]].append(r)
        for gid, rows in games.items():
            day = rows[0]["game_date"]
            try:
                if not gid.isdecimal() or any(
                    r["game_date"] != day
                    or r["season"] != str(year)
                    or r["season_type"] != rows[0]["season_type"]
                    for r in rows
                ):
                    raise ValueError("Inconsistent fixture")
                if not in_season(
                    day,
                    year,
                    "REGULAR" if rows[0]["season_type"] == "2" else "PLAYOFFS",
                ):
                    raise ValueError("Invalid season")
                teams, values = totals(rows)
            except ValueError:
                audit["rejected"] += 1
                continue
            events[day].append((gid, teams, values))
            audit["accepted"] += 1
    return events


def prior_context(fixtures, events, window=20):
    """Fixture availability is independent of the target box score."""
    history = defaultdict(lambda: deque(maxlen=window))
    out = {}
    seen = set()
    for day in sorted(set(fixtures) | set(events)):
        for gid, teams in fixtures.get(day, {}).items():
            if len(teams) != 2 or len(set(teams)) != 2:
                raise ValueError("Bad pairing")
            if all(len(history[t]) == window for t in teams):
                out[day, gid] = np.mean([history[t] for t in teams], axis=(0, 1))
        for gid, teams, values in sorted(events.get(day, [])):
            if gid in seen:
                raise ValueError("Duplicate game")
            seen.add(gid)
            for t in teams:
                history[t].append(values)
    return out


def extensions(keys, minutes, context):
    values = np.array(
        [context.get((day, gid), (np.nan, np.nan)) for day, _, gid in keys]
    )
    return np.column_stack((values, values[:, 0] * minutes / 48))


def simultaneous(centered):
    """Max absolute centered error across all contrasts for one resampling design."""
    return float(np.quantile(np.max(np.abs(centered), axis=0), 0.975))


def evaluate(days, y, predictions):
    dates, groups = np.unique(days, return_inverse=True)
    scores = {name: metrics(y, p) for name, p in predictions.items()}
    draws = {}
    for block in (1, 7):
        weights = h21.resamples(len(dates), block)
        draws[str(block)] = {
            k: h21.sampled_metrics(y, p, groups, weights)
            for k, p in predictions.items()
        }
    checks = {}
    for a, b in PAIRS:
        diffs = {k: v[a] - v[b] for k, v in draws.items()}
        checks[a + "-" + b] = h21.contrast(scores[a], scores[b], diffs)
    for scheme, v in draws.items():
        radius = simultaneous(
            np.array(
                [
                    v[a][:, 0] - v[b][:, 0] - checks[a + "-" + b]["delta"]["log_loss"]
                    for a, b in PAIRS
                ]
            )
        )
        for check in checks.values():
            delta = check["delta"]["log_loss"]
            check.setdefault("simultaneous_log_loss", {})[scheme] = [
                delta - radius,
                delta + radius,
            ]
            check["passes"] &= delta + radius < 0
    eligible = [
        a
        for a in ARMS
        if all(v["passes"] for k, v in checks.items() if k.startswith(a + "-"))
    ]
    choice = min(
        eligible, key=lambda a: (scores[a]["log_loss"], len(a), a), default=None
    )
    return dict(metrics=scores, contrasts=checks, provisional_choice=choice)


def run(db, folder):
    meta, keys, x, prior, y, days, masks, base = h21.reference_cohort(db)
    if (
        meta["key_sha256"]
        != json.loads(Path("reports/H2.1.json").read_text())["key_sha256"]
    ):
        raise ValueError("Development keys changed")
    fixtures = defaultdict(dict)
    for day, gid, t, o in db.execute(
        """SELECT DISTINCT game_date,event_id,team_id,opponent_id
          FROM sports_dd WHERE game_date<?""",
        (h21.CUTS[-1],),
    ):
        teams = tuple(sorted((t, o)))
        if fixtures[day].setdefault(gid, teams) != teams:
            raise ValueError("Inconsistent teams")
    audit = dict(accepted=0, rejected=0, sha256={})
    history = archive(folder, audit)
    z = extensions(keys, prior[:, 0], prior_context(fixtures, history))
    predictions = {"frozen": base}
    missing = {}
    for arm, columns in {"control": [], **ARMS}.items():
        predictions[arm], missing[arm] = h21.candidate(
            x, z, y, masks, columns, predictions.get("control", base)
        )
    dev = masks[-1]
    return dict(
        protocol="387ce8b",
        independent=False,
        **meta,
        archive=audit,
        missing=missing,
        additional_abstentions={
            a: int((~np.isfinite(p)).sum()) for a, p in predictions.items()
        },
        max_control_distance=float(np.max(np.abs(predictions["control"] - base))),
        **evaluate(days[dev], y[dev], predictions),
    )


if __name__ == "__main__":
    h21.require_suites()
    path = Path(sys.argv[1]).resolve()
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        print(json.dumps(run(db, path.parent / "box"), indent=2, allow_nan=False))
    finally:
        db.close()
