"""Read published DD evidence only. Never run an engine or persist a forecast."""

import base64
from datetime import datetime, timedelta
import gzip
import hmac
import re
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zoneinfo import ZoneInfo

from data.telegram_radar import (
    STATUS,
    MAXIMUM,
    claim,
    select,
    priority,
    key,
    qualifies,
    presentable,
    message,
    connections,
)
from data.prospective import EAST, stale_fixture, sync_ledger

CITY = ZoneInfo("America/Mexico_City")
STATES = tuple(STATUS)
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
META = Path("reports/operation/evidencia.json")
parse = datetime.fromisoformat


def now():
    return datetime.now(CITY)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, body=None, method=None, headers=None):
    req = Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method,
    )
    with build_opener(NoRedirect).open(req, timeout=10) as response:
        return json.load(response)


def github(path, body=None):
    return request(
        "https://api.github.com/repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path,
        body,
        "PUT" if body else "GET",
        {"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
    )


class Journal:
    """Contents API requires the current file SHA on update, including races."""

    def __init__(self, event, api=github):
        if (
            event != "test-v1"
            and not event.isdecimal()
            and not re.fullmatch(r"day-\d{4}-\d{2}-\d{2}", event)
        ):
            raise ValueError("Invalid event")
        self.api = api
        self.path = f"contents/reports/notifications/{event}.json"
        try:
            file = api(self.path + "?ref=main")
        except HTTPError as error:
            if error.code != 404:
                raise
            self.entries = {}
            self.sha = None
        else:
            self.entries = json.loads(base64.b64decode(file["content"]))
            self.sha = file["sha"]

    def save(self):
        raw = (json.dumps(self.entries, indent=2, sort_keys=True) + "\n").encode()
        body = dict(
            branch="main",
            content=base64.b64encode(raw).decode(),
            message="Telegram DD · registro " + os.environ["GITHUB_RUN_ID"],
        )
        if self.sha:
            body["sha"] = self.sha
        self.sha = self.api(self.path, body)["content"]["sha"]

    def reserve(self, ids, plan=None):
        # A player's first reservation seals its audience, also for legacy entries.
        fresh = []
        for pid in ids:
            if pid not in self.entries:
                self.entries[pid] = dict(
                    status="RESERVED",
                    at=now().isoformat(),
                    run=os.environ["GITHUB_RUN_ID"],
                )
                if plan:
                    self.entries[pid]["recipients"] = plan(pid)
                fresh.append(pid)
        if fresh:
            self.save()
        return fresh


def private_id(value):
    value = value.strip()
    if re.fullmatch(r"[0-9]{1,16}", value) and 0 < int(value) < 2**52:
        return str(int(value))
    return None


def recipients():
    primary = private_id(os.environ.get("TELEGRAM_CHAT_ID", ""))
    if not primary:
        raise ValueError("Invalid principal")
    key = os.environ["TELEGRAM_BOT_TOKEN"].encode()
    ids = dict.fromkeys([primary])
    for raw in re.split(r"[,\s]+", os.environ.get("TELEGRAM_EXTRA_CHAT_IDS", "")):
        if not raw:
            continue
        chat = private_id(raw)
        if chat:
            ids[chat] = None
        else:
            print("::warning::Destinatario adicional inválido omitido")
    return {
        hmac.digest(key, ("telegram-dd:" + chat).encode(), "sha256").hex()[:32]: chat
        for chat in ids
    }


def send(text, chat=None):
    try:
        response = request(
            "https://api.telegram.org/bot"
            + os.environ["TELEGRAM_BOT_TOKEN"]
            + "/sendMessage",
            dict(chat_id=chat or os.environ["TELEGRAM_CHAT_ID"], text=text),
        )
        if response.get("ok") is True and isinstance(
            response["result"]["message_id"], int
        ):
            return "CONFIRMED"
    except HTTPError as exc:
        if 400 <= exc.code < 500:
            return "REJECTED"
    except Exception:
        pass
    return "UNCERTAIN"


def parts(text):
    if len(text.encode("utf-16-le")) <= 8192:
        return [text]
    chunks = []
    current = ""
    size = 0
    for line in text.splitlines(keepends=True):
        units = len(line.encode("utf-16-le")) // 2
        if current and size + units > 4050:
            chunks.append(current)
            current = ""
            size = 0
        for char in line:
            units = 2 if ord(char) > 65535 else 1
            if size + units > 4050:
                chunks.append(current)
                current = ""
                size = 0
            current += char
            size += units
    chunks.append(current)
    return [f"[{i}/{len(chunks)}]\n{chunk}" for i, chunk in enumerate(chunks, 1)]


def window(stamp, tip):
    return timedelta(0) < tip - stamp <= timedelta(minutes=22, seconds=30)


def verify(game, fetch=request):
    event = game["game_id"]
    day = game["game_date"]
    board = fetch(ESPN + "scoreboard?dates=" + day.replace("-", ""))
    item = next((e for e in board["events"] if e["id"] == event), None)
    if not item:
        return None
    box = fetch(ESPN + "summary?event=" + event)
    header = box["header"]
    if (
        header["id"] != event
        or box.get("plays")
        or header.get("actualStartDate")
        or header.get("actualStartTime")
    ):
        return None
    sides = {
        game["location"].lower(): game["team_id"],
        "away" if game["location"] == "HOME" else "home": game["opponent_id"],
    }
    tip = parse(item["date"])
    if tip.astimezone(EAST).date().isoformat() != day:
        return None
    for fixture in (item, item["competitions"][0], header["competitions"][0]):
        status = fixture["status"]["type"]
        if (
            fixture["id"] != event
            or parse(fixture["date"]) != tip
            or status["state"] != "pre"
            or status["name"] not in ("STATUS_SCHEDULED", "STATUS_DELAYED")
            or status["completed"]
            or fixture.get("actualStartDate")
            or fixture.get("actualStartTime")
        ):
            return None
        if (
            fixture is not item
            and {t["homeAway"]: t["id"] for t in fixture["competitors"]} != sides
        ):
            return None
    return tip


def eligible(row, db):
    player = row["player"]
    game = player["next_game"]
    event = game["game_id"]
    pid = player["espn_player_id"]
    if (
        not qualifies(row)
        or not pid
        or "UNVERIFIED_SCHEDULE_CHANGE" in row["warnings"]
        or stale_fixture(db, event, game["game_date"])
    ):
        return False
    if db.execute(
        "SELECT 1 FROM dd_results WHERE event=? UNION ALL SELECT 1 FROM dd_starts WHERE event=?",
        (event, event),
    ).fetchone():
        return False
    for table in ("dd_revisions", "frozen_dd"):
        saved = db.execute(
            f"SELECT day,payload FROM {table} WHERE player=? AND event=? ORDER BY rowid DESC LIMIT 1",
            (pid, event),
        ).fetchone()
        if saved:
            p = json.loads(saved[1])
            return (
                saved[0] == game["game_date"]
                and p["team"] == game["team_id"]
                and p["opponent"] == game["opponent_id"]
                and p["grade"]
                == row["grade"]
                == row["analysis"]["ranked_links"][0]["grade"]
                and p["sports"]["probability"] == row["sports"]["probability"]
                and p["availability"] == row["availability"]
            )
    return False


def gate(meta, mode):
    if mode == "test":
        return
    stamp = now()
    day = stamp.astimezone(EAST).date().isoformat()
    due = mode in ("audit", "prepare")
    plan = Path("reports/notifications") / f"day-{day}.json"
    if not due and any(g.get("game_date") == day for g in meta["fixtures"].values()):
        # One inexpensive scoreboard read. Both sources are checked again before delivery.
        board = request(ESPN + "scoreboard?dates=" + day.replace("-", ""))
        due = any(
            event["id"] in meta["fixtures"]
            and event["status"]["type"]["state"] == "pre"
            and (
                window(stamp, parse(event["date"]))
                or (
                    not plan.exists()
                    and timedelta(0)
                    < parse(event["date"]) - stamp
                    <= timedelta(minutes=105)
                )
            )
            for event in board["events"]
        )
    if due:
        run = meta["run"]
        if not run.isdecimal():
            raise ValueError("Invalid run")
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("artifact=" + run, file=output)


def candidates(meta, blocked=None):
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=ON")
    if not Path("reports/ledger").is_dir() or sync_ledger(db, Path("reports/ledger")):
        raise ValueError("Divergent ledger")
    if not db.execute("SELECT 1 FROM frozen_dd LIMIT 1").fetchone():
        raise ValueError("Empty ledger")
    groups = {}
    seen = set()
    with gzip.open("universal/jugadores.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            player = row["player"]
            g = player.get("next_game")
            if (
                blocked is not None
                and g
                and player.get("espn_player_id")
                and row["availability"] in ("Out", "Doubtful")
            ):
                blocked.add(key(row))
            if not g or not g.get("scheduled_at") or not eligible(row, db):
                continue
            event = g["game_id"]
            pid = player["espn_player_id"]
            fixture = meta["fixtures"][event]
            if (
                fixture["game_date"] != g["game_date"]
                or parse(fixture["scheduled_at"]) != parse(g["scheduled_at"])
                or {fixture["team_id"], fixture["opponent_id"]}
                != {g["team_id"], g["opponent_id"]}
            ):
                raise ValueError("Fixture mismatch")
            if (event, pid) in seen:
                raise ValueError("Duplicate candidate")
            seen.add((event, pid))
            if parse(meta["checked"]) >= parse(g["scheduled_at"]):
                continue
            groups.setdefault(event, []).append(row)
    db.close()
    return {k: sorted(v, key=priority) for k, v in groups.items()}


def deliver(entry, text, guard, post=send, pause=None):
    if not guard():
        entry["status"] = "STOPPED"
        return
    chunks = parts(text() if callable(text) else text)
    statuses = entry.setdefault("part_status", ["RESERVED"] * len(chunks))
    if len(statuses) != len(chunks) or any(status != "RESERVED" for status in statuses):
        raise ValueError("Invalid part reservation")
    entry.update(parts=len(chunks), confirmed=0)
    for i, chunk in enumerate(chunks):
        if i and not guard():
            entry["status"] = "STOPPED"
            break
        try:
            entry["status"] = post(chunk)
        except Exception:
            entry["status"] = "UNCERTAIN"
        statuses[i] = entry["status"]
        if entry["status"] != "CONFIRMED":
            break
        entry["confirmed"] += 1
        (pause or time.sleep)(1.1)


def dispatch(event, rows, store=Journal, audience=None):
    game = rows[0]["player"]["next_game"]
    if game["game_date"] != now().astimezone(EAST).date().isoformat():
        return True
    tip = verify(game)
    if not tip or not window(now(), tip):
        return True
    journal = store(event)
    players = {r["player"]["espn_player_id"]: r for r in rows}
    if audience is None:
        audience = recipients()

    def plan(pid):
        # HH:MM has fixed length. Render again immediately before delivery.
        count = len(parts(message(players[pid], now(), tip)))
        return {
            alias: dict(status="RESERVED", part_status=["RESERVED"] * count)
            for alias in audience
        }

    fresh = journal.reserve(players, plan)
    if not fresh:
        return True
    ok = True
    try:
        for pid in fresh:
            entry = journal.entries[pid]
            row = players[pid]

            def guard():
                return verify(row["player"]["next_game"]) == tip and window(now(), tip)

            text = message(row, now(), tip)
            for alias, target in entry["recipients"].items():
                try:
                    deliver(
                        target,
                        text,
                        guard,
                        post=lambda chunk: send(chunk, audience[alias]),
                    )
                except Exception:
                    target["status"] = "CHECK_FAILED"
                target["part_status"] = [
                    "NOT_SENT" if state == "RESERVED" else state
                    for state in target["part_status"]
                ]
                print(event, pid, alias, target["status"])
            complete = all(
                t["status"] == "CONFIRMED" for t in entry["recipients"].values()
            )
            entry["status"] = "CONFIRMED" if complete else "INCOMPLETE"
            ok = complete and ok
    finally:
        journal.save()
    return ok


def day_rows(meta, day, blocked, refresh=False):
    groups = candidates(meta, blocked)
    rows = {}
    tips = {}
    for event, group in groups.items():
        game = group[0]["player"]["next_game"]
        if game["game_date"] != day:
            continue
        tip = verify(game)
        if tip and tip > now():
            tips[event] = tip
            rows.update({key(r): r for r in group if presentable(r)})
    if refresh and rows:
        from data.availability import capture, resolve

        data = capture([r["player"]["next_game"] for r in rows.values()])
        for k, row in list(rows.items()):
            fresh = resolve(row["player"], data, now())
            if fresh["status"] in ("Out", "Doubtful"):
                blocked.add(k)
                del rows[k]
            elif fresh["status"] in STATUS and fresh.get("source"):
                row["availability"] = fresh["status"]
    return rows, tips


def run_day(meta, prepare=False, store=Journal):
    day = now().astimezone(EAST).date().isoformat()
    journal = store("day-" + day)
    if prepare and journal.entries:
        print("Selección ya registrada", day)
        return
    blocked = set(journal.entries.get("blocked", []))
    rows, tips = day_rows(meta, day, blocked, refresh=not prepare)
    if not journal.entries:
        # No late first selection from an incomplete slate.
        board = request(ESPN + "scoreboard?dates=" + day.replace("-", ""))
        scheduled = [
            e
            for e in board["events"]
            if e["status"]["type"]["name"]
            not in ("STATUS_POSTPONED", "STATUS_CANCELLED", "STATUS_CANCELED")
        ]
        if not scheduled or any(
            e["status"]["type"]["state"] != "pre"
            or parse(e["date"]) <= now()
            or e["id"] not in meta["fixtures"]
            for e in scheduled
        ):
            raise RuntimeError("Incomplete or started slate")
        plan = select(rows.values())
        plan.update(
            day=day,
            run=meta["run"],
            created=now().isoformat(),
            original=plan["selected"].copy(),
        )
        journal.entries = plan
        journal.save()
        print(
            "Jornada", day, len(plan["stars"]), plan["selected"], len(plan["reserves"])
        )
    if prepare:
        return
    plan = journal.entries
    if (
        plan["day"] != day
        or len(plan["selected"]) > MAXIMUM
        or len(plan["claimed"]) > MAXIMUM
    ):
        raise ValueError("Invalid daily journal")
    due = {
        k
        for k, r in rows.items()
        if window(now(), tips[r["player"]["next_game"]["game_id"]])
    }
    blocked.intersection_update(plan["stars"])
    old_blocked = plan.get("blocked", [])
    plan["blocked"] = sorted(blocked)
    fresh = claim(plan, blocked, due)
    # Blocked slots must survive the next publication even if the game disappears.
    if fresh or old_blocked != plan["blocked"]:
        journal.save()
    if not fresh:
        return
    audience = recipients()
    ok = True
    for event in dict.fromkeys(k.split("/")[0] for k in fresh):
        batch = [rows[k] for k in fresh if k.split("/")[0] == event]
        try:
            ok = dispatch(event, batch, store, audience) and ok
        except Exception:
            print("::error::Comprobación o registro fallido", event)
            ok = False
    if not ok:
        raise RuntimeError("Entrega incompleta")


def main(mode):
    meta = json.loads(META.read_text())
    if mode == "gate":
        gate(meta, os.environ["MODE"])
        return
    if mode == "prepare":
        return run_day(meta, prepare=True)
    if not all(os.environ.get(k) for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")):
        raise RuntimeError("Secretos de Telegram ausentes")
    if mode == "test":
        recipients()
        journal = Journal("test-v1")
        if journal.reserve(["PRUEBA"]):
            entry = journal.entries["PRUEBA"]
            deliver(
                entry,
                "🧪 PRUEBA | NBA DOUBLE DOUBLE\nVerificación de Telegram. Sin señal de producción.",
                lambda: True,
            )
            journal.save()
        status = journal.entries["PRUEBA"]["status"]
        print("PRUEBA", status)
        if status != "CONFIRMED":
            raise RuntimeError("Prueba sin confirmar")
        return
    if mode != "live":
        raise ValueError("Invalid mode")
    recipients()  # Validate before consuming slots.
    run_day(meta)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as error:
        print("::error::Telegram DD", type(error).__name__)
        sys.exit(1)
