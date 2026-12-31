"""First pregame forecast only. Never settle missing appearances as negative DD."""

from datetime import datetime
from zoneinfo import ZoneInfo
import json

EAST = ZoneInfo("America/New_York")


def register(db, row):
    now = datetime.now(EAST)
    p = row["player"]
    game = p.get("next_game") or {}
    if (
        not game.get("game_id")
        or not p["espn_player_id"]
        or not p["cutoff"] < now.date().isoformat() < game["game_date"]
    ):
        return False
    schema(db)
    record = dict(
        sports=row["sports"],
        grade=row["grade"],
        availability=row["availability"],
        key=p["player_id"],
        cutoff=p["cutoff"],
        opponent=game.get("opponent_id"),
        team=game.get("team_id"),
    )
    return bool(
        db.execute(
            "INSERT OR IGNORE INTO frozen_dd VALUES(?,?,?,?,?)",
            (
                p["espn_player_id"],
                game["game_id"],
                game["game_date"],
                now.isoformat(),
                json.dumps(record, allow_nan=False),
            ),
        ).rowcount
    )


def followup(db):
    from sports_probability.calibration import metrics

    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='frozen_dd'").fetchone():
        return dict(registered=0, scored=0, metrics=None)
    outcomes = []
    for raw, label in db.execute(
        """SELECT f.payload,g.dd FROM frozen_dd f LEFT JOIN sports_dd g
       ON g.event_id=f.event AND g.espn_player_id=f.player AND g.game_date=f.day
       AND g.team_id=json_extract(f.payload,'$.team') AND g.opponent_id=json_extract(f.payload,'$.opponent')
       AND g.game_date<?""",
        (datetime.now(EAST).date().isoformat(),),
    ):
        record = json.loads(raw)
        outcomes.append((record["sports"]["probability"], label, record["grade"]))
    scored = [r for r in outcomes if None not in r[:2]]
    y = [r[1] for r in scored]
    return dict(
        registered=len(outcomes),
        scored=len(y),
        unresolved=sum(r[1] is None for r in outcomes),
        metrics=metrics(y, [r[0] for r in scored]) if len(set(y)) == 2 else None,
        by_grade={
            str(g): dict(
                n=sum(k == g for _, _, k in scored),
                dd=sum(v for _, v, k in scored if k == g),
            )
            for g in set(r[2] for r in scored)
        },
    )


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS frozen_dd(
        player TEXT,event TEXT,day TEXT,created TEXT,payload TEXT,
        PRIMARY KEY(player,event))""")


def restore(db, stream):
    """Restore the original dated ledger into a clean Actions cache."""
    with db:
        schema(db)
        for line in stream:
            row = json.loads(line)
            stamp = datetime.fromisoformat(row["created"])
            p = row["payload"]
            if (
                not stamp.tzinfo
                or not p["cutoff"]
                < stamp.astimezone(EAST).date().isoformat()
                < row["day"]
            ):
                raise ValueError("Invalid archived timestamp")
            db.execute(
                "INSERT OR IGNORE INTO frozen_dd VALUES (?,?,?,?,?)",
                (
                    row["player"],
                    row["event"],
                    row["day"],
                    row["created"],
                    json.dumps(p, allow_nan=False),
                ),
            )
