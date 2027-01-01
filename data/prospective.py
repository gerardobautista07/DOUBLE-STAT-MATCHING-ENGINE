"""Append-only forecasts and results. Isolate schedule changes from primary scores."""

from datetime import datetime, datetime as Timestamp
from zoneinfo import ZoneInfo
import json
import lzma
import os
from tempfile import TemporaryDirectory

EAST = ZoneInfo("America/New_York")


def pregame(now, cutoff, day, tip):
    if not cutoff < now.date().isoformat() <= day:
        return False
    if not tip:
        return now.date().isoformat() < day
    try:
        start = Timestamp.fromisoformat(tip.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return False
    return bool(
        start.tzinfo
        and start.astimezone(EAST).date().isoformat() == day
        and now < start
    )


def latest_change(db, event):
    return db.execute(
        """SELECT state,day,detected,seq,previous_day FROM dd_schedule
        WHERE event=? ORDER BY seq DESC LIMIT 1""",
        (event,),
    ).fetchone()


def observe(db, event, day, state, source, now, reason=None):
    """One immutable timeline per event, even for players absent from today's scan."""
    original = db.execute(
        "SELECT day FROM frozen_dd WHERE event=? ORDER BY created,rowid LIMIT 1",
        (event,),
    ).fetchone()
    if not original:
        return None
    last = latest_change(db, event)
    if last and last[0] == "CANCELLED":
        return last
    previous = last[1] if last else original[0]
    if previous == day and state == (last[0] if last else "RESCHEDULED"):
        return last
    seq = last[3] + 1 if last else 1
    db.execute(
        "INSERT INTO dd_schedule VALUES(?,?,?,?,?,?,?,?,?)",
        (
            event,
            seq,
            original[0],
            previous,
            day,
            state,
            str(reason) if reason else None,
            str(source),
            now.isoformat(),
        ),
    )
    return latest_change(db, event)


def record_start(db, event, day, stamp, source, now):
    """Accept observed starts only, never infer one from the fixture time."""
    if not stamp:
        return
    instant = Timestamp.fromisoformat(stamp.replace("Z", "+00:00"))
    if (
        not instant.tzinfo
        or instant > now
        or instant.astimezone(EAST).date().isoformat() != day
    ):
        raise ValueError("Invalid actual start")
    db.execute(
        "INSERT OR IGNORE INTO dd_starts VALUES(?,?,?,?,?)",
        (event, day, instant.isoformat(), source, now.isoformat()),
    )


def rejected_date(db, event, day, source, now, reason="UNVERIFIED_DATE"):
    original = db.execute(
        "SELECT day FROM frozen_dd WHERE event=? ORDER BY created,rowid LIMIT 1",
        (event,),
    ).fetchone()
    if not original:
        return False
    last = latest_change(db, event)
    expected = last[1] if last else original[0]
    if not stale_fixture(db, event, day):
        return False
    db.execute(
        "INSERT OR IGNORE INTO dd_incidents VALUES(?,?,?,?,?,?,?,?)",
        (
            event,
            last[3] if last else 0,
            original[0],
            expected,
            str(day),
            reason,
            str(source),
            now.isoformat(),
        ),
    )
    return True


def comparable(record):
    # Query time alone does not change the forecast or the published injury report.
    report = record.get("availability_report")
    if not report:
        return record
    evidence = [
        {k: v for k, v in item.items() if k not in ("queried", "index_queried")}
        for item in report.get("evidence", [])
    ]
    return dict(record, availability_report=dict(report, evidence=evidence))


def stale_fixture(db, event, day):
    last = latest_change(db, event)
    if last:
        return last[0] != "RESCHEDULED" or last[1] != day
    return bool(
        db.execute(
            "SELECT 1 FROM frozen_dd WHERE event=? AND day!=? LIMIT 1", (event, day)
        ).fetchone()
    )


def register(db, row):
    now = datetime.now(EAST)
    p = row["player"]
    game = p.get("next_game") or {}
    if not game.get("game_id") or not p["espn_player_id"]:
        return False
    schema(db)
    source = game.get("source") or "ESPN scoreboard"
    reason = game.get("reason") or game.get("reschedule_reason")
    if rejected_date(db, game["game_id"], game.get("game_date"), source, now):
        row.setdefault("warnings", []).append("UNVERIFIED_SCHEDULE_CHANGE")
        return False
    if not pregame(now, p["cutoff"], game["game_date"], game.get("scheduled_at")):
        return False
    record = dict(
        sports=row["sports"],
        arena=game.get("arena"),
        schedule_source=source,
        schedule_reason=reason,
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
    if "availability_report" in row:
        record["availability_report"] = row["availability_report"]
        record["nba_player_id"] = p.get("nba_player_id")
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
    if rejected_date(
        db,
        event,
        day,
        record.get("schedule_source") or "forecast",
        Timestamp.fromisoformat(created),
    ):
        return False
    original = db.execute(
        "SELECT day,created,payload FROM frozen_dd WHERE player=? AND event=?", args[:2]
    ).fetchone()
    instant = Timestamp.fromisoformat(created)
    if original and instant < Timestamp.fromisoformat(original[1]):
        raise ValueError("Out-of-order forecast")
    if db.execute(
        "SELECT 1 FROM dd_results WHERE event=? UNION ALL SELECT 1 FROM dd_starts WHERE event=?",
        (event, event),
    ).fetchone():
        return False
    change = latest_change(db, event)
    if original is None:
        db.execute("INSERT INTO frozen_dd VALUES (?,?,?,?,?)", args)
        return True
    latest = db.execute(
        "SELECT day,created,payload FROM dd_revisions WHERE player=? AND event=? ORDER BY rowid DESC LIMIT 1",
        args[:2],
    ).fetchone()
    prior = latest or original
    if (
        prior[0] != day
        or comparable(json.loads(prior[2])) != comparable(record)
        or (
            change
            and Timestamp.fromisoformat(prior[1]) < Timestamp.fromisoformat(change[2])
        )
    ):
        db.execute("INSERT OR IGNORE INTO dd_revisions VALUES (?,?,?,?,?)", args)
    return False


def settle(db):
    """Snapshot both outcomes only for closed days and matching teams."""
    schema(db)
    now = datetime.now(EAST)
    rows = db.execute(
        """SELECT f.player,f.event,s.game_date,g.dd,s.dd,s.label_source
        FROM frozen_dd f JOIN sports_dd s ON s.event_id=f.event AND s.espn_player_id=f.player
        JOIN effective_player_games g USING(espn_player_id,event_id)
        LEFT JOIN dd_results r ON r.player=f.player AND r.event=f.event
        WHERE r.event IS NULL AND s.dd IS NOT NULL AND g.dd IS NOT NULL
        AND s.game_date<?
        AND s.team_id=json_extract(f.payload,'$.team')
        AND s.opponent_id=json_extract(f.payload,'$.opponent')
        AND s.location=coalesce(json_extract(f.payload,'$.location'),s.location)
        AND s.season_end=coalesce(json_extract(f.payload,'$.season'),s.season_end)
        AND s.season_type=coalesce(json_extract(f.payload,'$.competition'),s.season_type)""",
        (now.date().isoformat(),),
    ).fetchall()
    for player, event, day, historical, sports, source in rows:
        change = observe(db, event, day, "RESCHEDULED", source, now)
        if not change or change[0] != "CANCELLED":
            db.execute(
                "INSERT INTO dd_results VALUES(?,?,?,?,?,?,?,?)",
                (
                    player,
                    event,
                    day,
                    now.isoformat(),
                    "PLAYED",
                    historical,
                    sports,
                    source,
                ),
            )


def scores(outcomes):
    from sports_probability.calibration import metrics

    scored = [r for r in outcomes if None not in r[:2]]
    y = [r[1] for r in scored]
    return dict(
        scored=len(y),
        metrics=metrics(y, [r[0] for r in scored]) if len(set(y)) == 2 else None,
        brier=sum((p - v) ** 2 for p, v, _ in scored) / len(y) if y else None,
        by_grade={
            str(g): dict(
                n=sum(k == g for _, _, k in scored),
                dd=sum(v for _, v, k in scored if k == g),
            )
            for g in set(r[2] for r in scored)
        },
    )


def last_revision(db, player, event, day, detected, start):
    # Compare instants, not ISO strings with potentially different UTC offsets.
    candidates = db.execute(
        """SELECT created,payload FROM (
            SELECT created,payload,rowid AS priority FROM dd_revisions
            WHERE player=? AND event=? AND day=?
            UNION ALL
            SELECT created,payload,0 FROM frozen_dd
            WHERE player=? AND event=? AND day=?
        ) ORDER BY priority DESC""",
        (player, event, day) * 2,
    )
    lower, upper = map(Timestamp.fromisoformat, (detected, start))
    return max(
        (
            (Timestamp.fromisoformat(t), raw)
            for t, raw in candidates
            if lower <= Timestamp.fromisoformat(t) < upper
        ),
        key=lambda pair: pair[0],
        default=None,
    )


def followup(db):
    schema(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='sports_dd'").fetchone():
        settle(db)
    main, separate, selections = [], [], []
    registered = unresolved = dnp = cancelled = postponed = affected = 0
    missing_start = missing_revision = 0
    for player, event, raw, label, status, day, state, detected, start in db.execute("""
        SELECT f.player,f.event,f.payload,r.sports_dd,r.status,r.day,c.state,c.detected,a.start
        FROM frozen_dd f LEFT JOIN dd_results r USING(player,event)
        LEFT JOIN dd_schedule c ON c.event=f.event AND c.seq=(
            SELECT max(seq) FROM dd_schedule WHERE event=f.event)
        LEFT JOIN dd_starts a ON a.event=f.event AND a.day=r.day
        ORDER BY f.event,f.player"""):
        registered += 1
        if state == "CANCELLED":
            cancelled += 1
            continue
        unresolved += status is None
        dnp += status == "DNP"
        postponed += state == "POSTPONED"
        if state:
            affected += 1
            if status != "PLAYED":
                continue
            if not start:
                missing_start += 1
                continue
            chosen = last_revision(db, player, event, day, detected, start)
            if not chosen:
                missing_revision += 1
                continue
            created, raw = chosen
            selections.append(
                dict(player=player, event=event, created=created.isoformat())
            )
        record = json.loads(raw)
        (separate if state else main).append(
            (record["sports"]["probability"], label, record["grade"])
        )
    return dict(
        incidents=db.execute("SELECT count(*) FROM dd_incidents").fetchone()[0],
        registered=registered,
        unresolved=unresolved,
        dnp=dnp,
        cancelled=cancelled,
        postponed=postponed,
        revisions=db.execute("SELECT count(*) FROM dd_revisions").fetchone()[0],
        rescheduled=dict(
            registered=affected,
            missing_start=missing_start,
            missing_revision=missing_revision,
            selected=selections,
            **scores(separate),
        ),
        **scores(main),
    )


TABLES = (
    "frozen_dd",
    "dd_revisions",
    "dd_results",
    "dd_schedule",
    "dd_starts",
    "dd_incidents",
)


def schema(db):
    # REPLACE performs a delete before insert. Make the immutable triggers apply to it too.
    db.execute("PRAGMA recursive_triggers=ON")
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
    db.execute("CREATE INDEX IF NOT EXISTS frozen_event ON frozen_dd(event,created)")
    db.execute("CREATE INDEX IF NOT EXISTS results_event ON dd_results(event)")
    db.execute("""CREATE TABLE IF NOT EXISTS dd_schedule(
        event TEXT NOT NULL, seq INTEGER NOT NULL, original_day TEXT NOT NULL,
        previous_day TEXT, day TEXT, state TEXT NOT NULL, reason TEXT,
        source TEXT NOT NULL, detected TEXT NOT NULL, PRIMARY KEY(event,seq),
        CHECK(state IN ('RESCHEDULED','POSTPONED','CANCELLED')),
        CHECK(state!='RESCHEDULED' OR day IS NOT NULL))""")
    db.execute("""CREATE TABLE IF NOT EXISTS dd_starts(
        event TEXT PRIMARY KEY,day TEXT NOT NULL,start TEXT NOT NULL,
        source TEXT NOT NULL,detected TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS dd_incidents(
        event TEXT NOT NULL, seq INTEGER NOT NULL, original_day TEXT NOT NULL,
        expected_day TEXT, proposed_day TEXT NOT NULL, reason TEXT NOT NULL,
        source TEXT NOT NULL, detected TEXT NOT NULL,
        PRIMARY KEY(event,seq,proposed_day,reason,source))""")
    for table in TABLES:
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


def refresh_tip(game, schedule):
    """Attach kickoff only to the exact scheduled fixture, including both team IDs."""
    if not game:
        return
    from data.game_schedule import scheduled_contexts
    from engine.daily import BASE, get

    day = game["game_date"]
    if day not in schedule:
        schedule[day] = scheduled_contexts(
            get(BASE + "/scoreboard?dates=" + day.replace("-", ""))
        )
    fields = (
        "game_id",
        "game_date",
        "team_id",
        "opponent_id",
        "season_end",
        "season_type",
        "location",
    )
    for candidate in schedule[day].get(game["team_id"], []):
        if all(game.get(f) == candidate[f] for f in fields):
            game["scheduled_at"] = candidate["scheduled_at"]
            return
    game.pop("scheduled_at", None)


def inspect_summary(db, box, event, players, url, now):
    """Accept schedule changes only for the same fixture, never on a missing response."""
    from data.history_batch import event_context, timestamp_day

    header = box["header"]
    (game,) = header["competitions"]
    if str(header["id"]) != event or str(game.get("id", event)) != event:
        raise ValueError("Event mismatch")
    teams = {
        str((c.get("team") or {}).get("id") or c.get("id")) for c in game["competitors"]
    }
    if not any({p["team"], p["opponent"]} == teams for p in players.values()):
        raise ValueError("Team mismatch")
    status = (game.get("status") or header.get("status") or {}).get("type", {})
    name = status.get("name")
    reason = (
        game.get("reason")
        or (game.get("status") or {}).get("reason")
        or status.get("reason")
        or game.get("notes")
        or header.get("notes")
    )
    if reason and not isinstance(reason, str):
        reason = json.dumps(reason, ensure_ascii=False)
    if name in (
        "STATUS_CANCELED",
        "STATUS_CANCELLED",
        "STATUS_POSTPONED",
        "STATUS_SCHEDULED",
    ):
        if db.execute("SELECT 1 FROM dd_results WHERE event=?", (event,)).fetchone():
            return None
        state = {
            "STATUS_SCHEDULED": "RESCHEDULED",
            "STATUS_POSTPONED": "POSTPONED",
        }.get(name, "CANCELLED")
        day = timestamp_day(game["date"]) if state == "RESCHEDULED" else None
        if day:
            from data.history_batch import season_context, COMPETITIONS
            from data.season_calendar import in_season

            year, kind = season_context(header)
            sides = {
                c["homeAway"].upper(): str(c["team"]["id"]) for c in game["competitors"]
            }
            if (
                str(game.get("id")) != event
                or len(game["competitors"]) != 2
                or set(sides) != {"HOME", "AWAY"}
                or kind not in COMPETITIONS
                or not in_season(day, year, COMPETITIONS[kind])
                or status.get("completed")
                or Timestamp.fromisoformat(game["date"].replace("Z", "+00:00")) <= now
                or not all(
                    {p["team"], p["opponent"]} == teams
                    and (not p.get("season") or p["season"] == year)
                    and (
                        not p.get("competition")
                        or p["competition"] == COMPETITIONS[kind]
                    )
                    and (not p.get("location") or sides.get(p["location"]) == p["team"])
                    for p in players.values()
                )
            ):
                raise ValueError("Unverified scheduled fixture")
        observe(db, event, day, state, url, now, reason or status.get("detail"))
        return None
    ctx = event_context(header)
    if not ctx:
        raise ValueError("Excluded event")
    day = ctx["game_date"]
    if not any(
        (not p.get("season") or p["season"] == ctx["season_end"])
        and (not p.get("competition") or p["competition"] == ctx["season_type"])
        and (not p.get("location") or ctx["sides"].get(p["location"]) == p["team"])
        for p in players.values()
    ):
        raise ValueError("Fixture mismatch")
    observe(db, event, day, "RESCHEDULED", url, now, reason)
    return ctx


def capture_start(db, box, event, day, url, now):
    header = box["header"]
    game = header["competitions"][0]
    start = (
        game.get("actualStartDate")
        or header.get("actualStartDate")
        or game.get("actualStartTime")
        or header.get("actualStartTime")
    )
    if not start:
        # Only a timestamp for the opening tip, never a later play or advertised time.
        start = next(
            (
                p["wallclock"]
                for p in box.get("plays") or []
                if p.get("wallclock")
                and p.get("period", {}).get("number") == 1
                and p.get("clock", {}).get("displayValue") == "12:00"
                and p.get("type", {}).get("text") == "Jump Ball"
            ),
            None,
        )
    if start:
        record_start(db, event, day, start, url, now)


def explicit_results(db, fetch):
    """Only a final ESPN box with an explicit team-matched appearance or DNP can fill a gap."""
    from data.history_batch import parse_boxscore
    from sports_probability.boxscore_stats import extract_stats
    from engine.daily import BASE

    now = datetime.now(EAST)
    schema(db)
    pending = {}
    for aid, event, raw, settled in db.execute(
        """SELECT f.player,f.event,f.payload,r.status FROM frozen_dd f
        LEFT JOIN dd_results r USING(player,event)
        LEFT JOIN dd_schedule c ON c.event=f.event AND c.seq=(
            SELECT max(seq) FROM dd_schedule WHERE event=f.event)
        LEFT JOIN dd_starts a ON a.event=f.event
        WHERE (c.state IS NULL OR c.state!='CANCELLED') AND (
          r.status IS NULL
          OR (r.status='PLAYED' AND c.state='RESCHEDULED' AND a.event IS NULL))""",
    ):
        pending.setdefault(event, {})[aid] = (settled, json.loads(raw))
    errors = {}
    for event, players in pending.items():
        box = None
        url = BASE + "/summary?event=" + event
        try:
            box = fetch(url)
            ctx = inspect_summary(
                db, box, event, {k: v[1] for k, v in players.items()}, url, now
            )
            if not ctx:
                continue
            day = ctx["game_date"]
            if latest_change(db, event):
                try:
                    capture_start(db, box, event, day, url, now)
                except (TypeError, ValueError, AttributeError) as exc:
                    errors[event] = f"Start not verified: {exc}"
            if all(v[0] for v in players.values()):
                continue
            rows, dnp = parse_boxscore(box, ctx, set(players))
            triples = {
                a: stats[:3] for a, _, *stats in extract_stats(box, ctx, set(players))
            }
            played = {r["espn_player_id"]: r["dd"] for r in rows}
            for team in box["boxscore"]["players"]:
                tid = str(team["team"]["id"])
                for group in team["statistics"]:
                    if not all(k in group["labels"] for k in ("PTS", "REB", "AST")):
                        continue
                    for item in group["athletes"]:
                        pid = str(item["athlete"]["id"])
                        if pid not in players:
                            continue
                        settled, p = players[pid]
                        if (
                            settled
                            or (p.get("season") and p["season"] != ctx["season_end"])
                            or tid != p["team"]
                            or {tid, p["opponent"]} != set(ctx["sides"].values())
                            or (
                                p.get("competition")
                                and p["competition"] != ctx["season_type"]
                            )
                            or (
                                p.get("location")
                                and ctx["sides"].get(p["location"]) != tid
                            )
                        ):
                            continue
                        if pid in dnp:
                            values = ("DNP", None, None)
                        elif pid in played and all(
                            k in group["labels"] for k in ("STL", "BLK")
                        ):
                            values = (
                                "PLAYED",
                                played[pid],
                                int(sum(v >= 10 for v in triples[pid]) >= 2),
                            )
                        else:
                            continue
                        db.execute(
                            "INSERT INTO dd_results VALUES(?,?,?,?,?,?,?,?)",
                            (pid, event, day, now.isoformat(), *values, url),
                        )
        except Exception as exc:
            errors[event] = str(exc)
            try:
                from data.history_batch import timestamp_day

                proposed = box["header"]["competitions"][0]["date"]
                day = timestamp_day(proposed)
            except (TypeError, KeyError, ValueError, IndexError, AttributeError):
                continue
            rejected_date(db, event, day, url, now, "PROVIDER_MISMATCH")
    return errors


def sync_ledger(db, folder, write=False):
    """Replicate immutable SQLite rows in dated, append-only Git batches."""
    from pathlib import Path

    folder = Path(folder)
    schema(db)
    tables = TABLES

    def encode(table, values):
        return json.dumps([table, *values], ensure_ascii=False, separators=(",", ":"))

    archived = set()
    with db:
        paths = sorted([*folder.glob("*.jsonl"), *folder.glob("*.jsonl.xz")])
        for path in paths:
            opener = lzma.open if path.suffix == ".xz" else open
            with opener(path, "rt", encoding="utf8") as stream:
                for line in stream:
                    table, *values = json.loads(line)
                    if table not in tables:
                        raise ValueError("Unknown ledger table")
                    if table in ("frozen_dd", "dd_revisions"):
                        player, event, day, stamp, raw = values
                        if not Timestamp.fromisoformat(stamp).tzinfo or not pregame(
                            Timestamp.fromisoformat(stamp).astimezone(EAST),
                            json.loads(raw)["cutoff"],
                            day,
                            json.loads(raw).get("tip"),
                        ):
                            raise ValueError("Late forecast")
                    placeholders = ",".join("?" for _ in values)
                    db.execute(
                        f"INSERT OR IGNORE INTO {table} VALUES({placeholders})", values
                    )
                    entry = encode(table, values)
                    if entry in archived:
                        raise ValueError("Duplicate ledger entry")
                    archived.add(entry)
        current = [
            encode(t, row)
            for t in tables
            for row in db.execute(f"SELECT * FROM {t} ORDER BY rowid")
        ]
        if archived - set(current):
            raise ValueError("Ledger divergence")
    new = [line for line in current if line not in archived]
    if write and new:
        folder.mkdir(exist_ok=True, parents=True)
        stamp = datetime.now(EAST).strftime("%Y%m%dT%H%M%S%f")
        # Even a repeated clock reading or DST rollback must follow prior batches.
        last = paths[-1].name.split(".")[0] if paths else ""
        if stamp <= last:
            base, _, suffix = last.partition("_")
            stamp = f"{base}_{int(suffix or 0)+1:06d}"
        raw = ("\n".join(new) + "\n").encode()
        with TemporaryDirectory(dir=folder) as tmp:
            pending = Path(tmp) / "batch"
            pending.write_bytes(lzma.compress(raw, preset=3))
            if lzma.decompress(pending.read_bytes()) != raw:
                raise ValueError("Ledger compression mismatch")
            os.link(pending, folder / (stamp + ".jsonl.xz"))
    return len(new)
