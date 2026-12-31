"""Append-only forecasts and results. Score only the first forecast per player-game."""

from datetime import datetime, datetime as Timestamp
from zoneinfo import ZoneInfo
import json

EAST = ZoneInfo("America/New_York")


def pregame(now, cutoff, day, tip):
    if not cutoff < now.date().isoformat() <= day:
        return False
    if not tip:
        return now.date().isoformat() < day
    start = Timestamp.fromisoformat(tip.replace("Z", "+00:00"))
    return bool(
        start.tzinfo
        and start.astimezone(EAST).date().isoformat() == day
        and now < start
    )


def register(db, row):
    now = datetime.now(EAST)
    p = row["player"]
    game = p.get("next_game") or {}
    if (
        not game.get("game_id")
        or not p["espn_player_id"]
        or not pregame(now, p["cutoff"], game["game_date"], game.get("scheduled_at"))
    ):
        return False
    schema(db)
    record = dict(
        sports=row["sports"],
        tip=game.get("scheduled_at"),
        season=game.get("season_end"),
        competition=game.get("season_type"),
        location=game.get("location"),
        grade=row["grade"],
        availability=row["availability"],
        key=p["player_id"],
        cutoff=p["cutoff"],
        opponent=game.get("opponent_id"),
        team=game.get("team_id"),
    )
    return insert_forecast(
        db,
        p["espn_player_id"],
        game["game_id"],
        game["game_date"],
        now.isoformat(),
        record,
    )


def insert_forecast(db, player, event, day, created, record):
    if not player or not event or not Timestamp.fromisoformat(created).tzinfo:
        raise ValueError("Invalid forecast identity or time")
    if not pregame(
        Timestamp.fromisoformat(created).astimezone(EAST),
        record["cutoff"],
        day,
        record.get("tip"),
    ):
        raise ValueError("Invalid archived timestamp")
    args = (player, event, day, created, json.dumps(record, allow_nan=False))
    original = db.execute(
        "SELECT day,created,payload FROM frozen_dd WHERE player=? AND event=?", args[:2]
    ).fetchone()
    if original is None:
        db.execute("INSERT INTO frozen_dd VALUES (?,?,?,?,?)", args)
        return True
    if original[0] != day or Timestamp.fromisoformat(created) < Timestamp.fromisoformat(
        original[1]
    ):
        raise ValueError("Rescheduled event or out-of-order forecast")
    latest = db.execute(
        "SELECT payload FROM dd_revisions WHERE player=? AND event=? ORDER BY created DESC LIMIT 1",
        args[:2],
    ).fetchone()
    if json.loads(latest[0] if latest else original[2]) != record:
        db.execute("INSERT OR IGNORE INTO dd_revisions VALUES (?,?,?,?,?)", args)
    return False


def settle(db):
    """Snapshot both outcomes only for closed days and matching teams."""
    schema(db)
    now = datetime.now(EAST)
    db.execute(
        """INSERT INTO dd_results
        SELECT f.player,f.event,f.day,?,'PLAYED',g.dd,s.dd,s.label_source
        FROM frozen_dd f JOIN sports_dd s ON s.event_id=f.event AND s.espn_player_id=f.player
        JOIN effective_player_games g USING(espn_player_id,event_id)
        LEFT JOIN dd_results r ON r.player=f.player AND r.event=f.event
        WHERE r.event IS NULL AND s.dd IS NOT NULL AND g.dd IS NOT NULL
        AND s.game_date=f.day AND f.day<?
        AND s.team_id=json_extract(f.payload,'$.team')
        AND s.opponent_id=json_extract(f.payload,'$.opponent')
        AND s.location=coalesce(json_extract(f.payload,'$.location'),s.location)
        AND s.season_end=coalesce(json_extract(f.payload,'$.season'),s.season_end)
        AND s.season_type=coalesce(json_extract(f.payload,'$.competition'),s.season_type)""",
        (now.isoformat(), now.date().isoformat()),
    )


def followup(db):
    from sports_probability.calibration import metrics

    schema(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='sports_dd'").fetchone():
        settle(db)
    outcomes = []
    for raw, label in db.execute("""SELECT f.payload,r.sports_dd FROM frozen_dd f
            LEFT JOIN dd_results r USING(player,event)"""):
        record = json.loads(raw)
        outcomes.append((record["sports"]["probability"], label, record["grade"]))
    scored = [r for r in outcomes if None not in r[:2]]
    y = [r[1] for r in scored]
    return dict(
        registered=len(outcomes),
        scored=len(y),
        revisions=db.execute("SELECT count(*) FROM dd_revisions").fetchone()[0],
        unresolved=len(outcomes)
        - db.execute("SELECT count(*) FROM dd_results").fetchone()[0],
        dnp=db.execute("SELECT count(*) FROM dd_results WHERE status='DNP'").fetchone()[
            0
        ],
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

    db.execute("""CREATE TABLE IF NOT EXISTS dd_revisions(
        player TEXT,event TEXT,day TEXT,created TEXT,payload TEXT,
        PRIMARY KEY(player,event,created,payload),
        FOREIGN KEY(player,event) REFERENCES frozen_dd(player,event))""")
    db.execute("""CREATE TABLE IF NOT EXISTS dd_results(
        player TEXT,event TEXT,day TEXT,recorded TEXT,status TEXT NOT NULL,
        historical_dd INTEGER,sports_dd INTEGER,source TEXT NOT NULL,
        PRIMARY KEY(player,event), FOREIGN KEY(player,event) REFERENCES frozen_dd(player,event),
        CHECK((status='PLAYED' AND historical_dd IS NOT NULL AND sports_dd IS NOT NULL
               AND historical_dd IN (0,1) AND sports_dd IN (0,1) AND historical_dd>=sports_dd)
           OR (status='DNP' AND historical_dd IS NULL AND sports_dd IS NULL)))""")
    for table in ("frozen_dd", "dd_results", "dd_revisions"):
        for action in ("UPDATE", "DELETE"):
            db.execute(
                f"""CREATE TRIGGER IF NOT EXISTS protect_{table}_{action}
                BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'Immutable DD ledger'); END"""
            )


def restore(db, stream):
    with db:
        schema(db)
        for line in stream:
            row = json.loads(line)
            key = row["player"], row["event"]
            saved = db.execute(
                "SELECT day,created,payload FROM frozen_dd WHERE player=? AND event=?",
                key,
            ).fetchone()
            if (
                saved
                and saved[0] == row["day"]
                and saved[1] == row["created"]
                and json.loads(saved[2]) == row["payload"]
            ):
                continue
            insert_forecast(db, *key, row["day"], row["created"], row["payload"])
