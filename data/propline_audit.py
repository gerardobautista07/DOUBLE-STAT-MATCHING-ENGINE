"""ODDS.1. Manual aggregate diagnostics only. No pricing data leaves memory."""

from collections import Counter, defaultdict
import sqlite3
import time
import math
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo
from datetime import datetime, timezone
import gzip
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://api.prop-line.com/v1/sports/basketball_nba/"
MARKET = "player_double_double"
BULK = "odds?markets=" + MARKET


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_api(path):
    if path not in ("events", BULK):
        raise ValueError("unexpected route")
    key = os.environ.get("PROPLINE_API_KEY", "").strip()
    if not key:
        raise RuntimeError("missing credential")
    req = Request(
        BASE + path,
        headers={
            "X-API-Key": key,
            "Accept-Encoding": "gzip",
            "Accept": "application/json",
        },
    )
    with build_opener(NoRedirect).open(req, timeout=25) as response:
        data = response.read()
        quota = {
            k: int(response.headers[k])
            for k in (
                "X-Daily-Limit",
                "X-Daily-Used",
                "X-Daily-Remaining",
                "X-Daily-Reset",
            )
            if (response.headers.get(k) or "").isdigit()
        }
        print(
            "HTTP",
            response.status,
            path,
            datetime.now(timezone.utc).isoformat(),
            "bytes",
            len(data),
            json.dumps(quota),
            flush=True,
        )
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        result = json.loads(data)
        if not isinstance(result, list):
            raise ValueError("unexpected schema")
        return result


def selections(events):
    for event in events:
        for book in event.get("bookmakers") or []:
            key = book.get("key", "")
            if not re.fullmatch("[a-z0-9_-]{1,50}", key):
                raise ValueError("unknown bookmaker format")
            for market in book.get("markets") or []:
                if market["key"] == MARKET:
                    for outcome in market["outcomes"]:
                        yield event, key, market, outcome


def shape(events):
    books = Counter()
    fields = Counter()
    for game, key, market, item in selections(events):
        books[key] += 1
        name = item.get("name", "").lower()
        fields[
            (
                name
                if name in ("yes", "no", "over", "under")
                else (
                    "player"
                    if name and name == (item.get("description") or "").lower()
                    else "other"
                )
            )
        ] += 1
        for k in (
            "player_team",
            "player_id",
            "price",
            "price_decimal",
            "point",
            "last_seen_at",
            "book_updated_at",
        ):
            if item.get(k) is not None:
                fields[k] += 1
    print("bulk", len(events), json.dumps(books), json.dumps(fields))


EAST = ZoneInfo("America/New_York")
MAX_AGE = 300  # local audit threshold, not a bookmaker SLA


def norm(value):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", value.casefold()))


def team(value):
    label = norm(value)
    return {"laclippers": "losangelesclippers", "lalakers": "losangeleslakers"}.get(
        label, label
    )


def instant(value):
    stamp = datetime.fromisoformat(value)
    if not stamp.tzinfo:
        raise ValueError("no offset")
    return stamp


def slate(board):
    games = {}
    for event in board["events"]:
        if event["status"]["type"]["state"] != "pre":
            continue
        sides = {
            x["homeAway"]: x["team"] for x in event["competitions"][0]["competitors"]
        }
        key = tuple(team(sides[s]["displayName"]) for s in ("home", "away"))
        if key in games:
            raise ValueError("ambiguous fixture")
        games[key] = (
            event["id"],
            instant(event["date"]),
            {team(t["displayName"]): t["id"] for t in sides.values()},
        )
    return games


def fixture(event, games):
    key = team(event["home_team"]), team(event["away_team"])
    if key not in games or event.get("live") or event["sport_key"] != "basketball_nba":
        return None
    gid, tip, teams = games[key]
    if instant(event["commence_time"]) != tip or event.get("espn_event_id") not in (
        None,
        gid,
    ):
        return None
    return gid, teams


def side(item):
    name = item["name"].casefold()
    point = item.get("point")
    if name in ("yes", "no") and point is None:
        return name
    if name in ("over", "under") and point == 0.5:
        return "yes" if name == "over" else "no"
    if point is None and name and name == (item.get("description") or "").casefold():
        return "yes"
    return None


def decimal(price):
    if type(price) != int or abs(price) < 100:
        return None
    return 1 + (price / 100 if price > 0 else 100 / -price)


def quality(market, item, stamp):
    errors = []
    price = item.get("price")
    value = decimal(price)
    if value is None:
        errors.append("missing_price" if price is None else "invalid_price")
    exact = item.get("price_decimal")
    if exact is not None:
        if type(exact) not in (int, float) or not math.isfinite(exact) or exact <= 1:
            errors.append("invalid_decimal")
        elif value is not None:
            american = 100 * (exact - 1) if exact >= 2 else -100 / (exact - 1)
            if abs(american - price) > 0.51 and not (exact == 2 and price == -100):
                errors.append("decimal_difference")
    if market.get("suspended_at"):
        errors.append("suspended")
    if market.get("period"):
        errors.append("partial_game")
    if item.get("dfs_odds_type") or item.get("payout_multiplier") is not None:
        errors.append("dfs")
    try:
        seen = instant(item["last_seen_at"])
        age = (stamp - seen).total_seconds()
        if age > MAX_AGE:
            errors.append("stale")
        if age < -5:
            errors.append("future")
        if seen < instant(market["last_update"]):
            errors.append("not_latest")
    except (KeyError, ValueError, TypeError):
        errors.append("time_unknown")
    return errors


def audit(events, games, roster, stamp):
    grouped = defaultdict(list)
    counts = Counter()
    players = set()
    matches = set()
    ages = []
    raw_games = set()
    flags_by_book = defaultdict(Counter)
    prices = defaultdict(list)
    exact_books = Counter()
    for event, book, market, item in selections(events):
        match = fixture(event, games)
        if not match:
            counts["outside_or_unmatched"] += 1
            continue
        gid, teams = match
        raw_games.add(gid)
        counts["rows"] += 1
        direction = side(item)
        counts[direction or "unknown_side"] += 1
        pid = item.get("player_id")
        if pid:
            players.add(pid)
        record = roster.get(pid)
        if not record:
            counts["unmatched"] += 1
            continue
        tid, name = record
        if teams.get(team(item.get("player_team") or "")) != tid:
            counts["team_conflict_or_unknown"] += 1
            continue
        matches.add(pid)
        if norm(item.get("description") or "") != norm(name):
            counts["name_variant"] += 1
        errs = quality(market, item, stamp)
        counts.update(errs)
        if errs:
            flags_by_book[book].update(errs)
        if item.get("price_decimal") is not None:
            exact_books[book] += 1
        if "time_unknown" not in errs:
            ages.append((stamp - instant(item["last_seen_at"])).total_seconds())
        if direction:
            grouped[gid, book, pid, direction].append((item, errs))
    offered = defaultdict(set)
    valid = defaultdict(set)
    sample = {}
    for key, rows in grouped.items():
        gid, book, pid, direction = key
        offered[gid, book, pid].add(direction)
        if len(rows) > 1:
            counts["duplicates"] += len(rows) - 1
            if len({(r.get("price"), r.get("price_decimal")) for r, _ in rows}) > 1:
                counts["conflicting_groups"] += 1
            continue
        item, errs = rows[0]
        if errs:
            continue
        valid[gid, book, pid].add(direction)
        prices["all"].append(item["price"])
        if book == "fanduel":
            prices[book].append(item["price"])
        sample[key] = (item["last_seen_at"], item["price"])

    def summary(table):
        return dict(
            games=len({g for g, b, p in table}),
            players=len({p for g, b, p in table}),
            pairs=len(table),
            both=sum(len(s) == 2 for s in table.values()),
            yes=len({p for (g, b, p), s in table.items() if "yes" in s}),
            no=len({p for (g, b, p), s in table.items() if "no" in s}),
        )

    print(
        "AUDIT",
        json.dumps(
            dict(
                games=len(raw_games),
                ids=len(players),
                mapped=len(matches),
                flags=counts,
                age_range=[min(ages), max(ages)] if ages else None,
                offered=summary(offered),
                valid=summary(valid),
                fd=summary({k: v for k, v in offered.items() if k[1] == "fanduel"}),
                fd_valid=summary({k: v for k, v in valid.items() if k[1] == "fanduel"}),
            )
        ),
    )
    print(
        "GAMES",
        json.dumps(
            {
                g: summary({k: v for k, v in offered.items() if k[0] == g})
                for g, _, _ in games.values()
            }
        ),
    )
    print(
        "DETAIL",
        json.dumps(
            dict(
                issues=flags_by_book,
                native_decimal=exact_books,
                ranges={
                    k: dict(
                        american=[min(v), max(v)],
                        converted=[decimal(min(v)), decimal(max(v))],
                    )
                    for k, v in prices.items()
                },
            )
        ),
    )
    return sample


def run():
    board = json.loads(Path("scoreboard.json").read_text())
    games = slate(board)
    if not games:
        raise ValueError("no future games")
    db = sqlite3.connect("file:.career/history.sqlite?mode=ro&immutable=1", uri=True)
    day = db.execute("select max(snapshot_date) from active_inventory").fetchone()[0]
    active = db.execute(
        "select nba_player_id,espn_team_id,full_name,identity_status from active_inventory where snapshot_date=?",
        (day,),
    ).fetchall()
    roster = {
        "nba:" + str(n): (t, name)
        for n, t, name, state in active
        if n and state == "VERIFIED"
    }
    teams = {t for _, _, sides in games.values() for t in sides.values()}
    print(
        "SQLITE",
        day,
        len(active),
        len(roster),
        "slate",
        len(games),
        len(teams),
        sum(t in teams for n, t, name, s in active),
        sum(t in teams for t, _ in roster.values()),
    )
    print(
        "HISTORY",
        db.execute(
            """SELECT count(*), sum(g.dd!=s.dd),sum(g.dd=1 AND s.dd=0) FROM effective_player_games g JOIN sports_dd s USING(espn_player_id,event_id) WHERE s.dd IS NOT NULL"""
        ).fetchone(),
    )
    print(
        "DISAGREEMENT",
        db.execute("""SELECT g.event_id,g.espn_player_id,g.game_date,s.pts,s.reb,s.ast
        FROM effective_player_games g JOIN sports_dd s USING(espn_player_id,event_id)
        WHERE g.dd!=s.dd ORDER BY g.game_date LIMIT 1""").fetchone(),
    )
    db.close()
    if os.getenv("COMPARE") != "true":
        events = read_api(BULK)
        shape(events)
        audit(events, games, roster, datetime.now(timezone.utc))
        return
    listed = read_api("events")
    print(
        "LISTED", len(listed), len({m[0] for e in listed if (m := fixture(e, games))})
    )
    samples = []
    for i in range(2):
        if i:
            time.sleep(65)
        events = read_api(BULK)
        stamp = datetime.now(timezone.utc)
        shape(events)
        samples.append(audit(events, games, roster, stamp))
    a, b = samples
    for book in (None, "fanduel"):
        common = [k for k in a.keys() & b.keys() if not book or k[1] == book]
        diff = [(instant(b[k][0]) - instant(a[k][0])).total_seconds() for k in common]
        print(
            "UPDATE",
            book or "all",
            len(common),
            sum(v > 0 for v in diff),
            sum(a[k][1] != b[k][1] for k in common),
            [min(diff), max(diff)] if diff else None,
        )


if __name__ == "__main__":
    try:
        run()
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code}") from None
    except Exception as exc:
        raise SystemExit(type(exc).__name__) from None
