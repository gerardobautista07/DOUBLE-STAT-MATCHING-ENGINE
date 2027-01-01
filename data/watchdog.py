"""Independent operational checks. Read the ledger into disposable SQLite only."""

import json
import hashlib
import os
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone, date
from pathlib import Path

from data.prospective import EAST, capture_start, latest_change, sync_ledger
from engine.daily import BASE, get

TITLE = "DD · Incidencias operativas"
UTC = timezone.utc
HOUR = timedelta(hours=1)
parse = datetime.fromisoformat
ACTIVE = parse("2027-01-01T02:32:34+00:00")


def read(path):
    return json.loads(Path(path).read_text())


def ledger():
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=ON")
    root = Path("reports/ledger")
    expected = read("reports/weekly/weekly.json")["ledger_files"]
    baseline = read("reports/H2.4.2-baseline.json")
    if any(expected.get(k) != v for k, v in baseline.items()):
        raise ValueError("Referencia histórica incompleta")
    for name, digest in expected.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Lote alterado: " + name)
    for _ in range(2):
        if sync_ledger(db, root):
            raise ValueError("Divergencia")
    n = db.execute("SELECT count(*) FROM frozen_dd").fetchone()[0]
    if not n or n < read("recovery/latest.json")["frozen_dd"]:
        raise ValueError("Faltan originales")
    return db


def inspect_game(db, event, day, now, state, fetch=get):
    change = latest_change(db, event)
    if state in ("STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_POSTPONED") or (
        change and (change[0] in ("CANCELLED", "POSTPONED") or change[1] != day)
    ):
        return {}
    saved = db.execute(
        "SELECT start FROM dd_starts WHERE event=? AND day=?", (event, day)
    ).fetchone()
    if not saved:
        url = BASE + "/summary?event=" + event
        box = fetch(url)
        header = box["header"]
        if str(header["id"]) != event or str(header["competitions"][0]["id"]) != event:
            raise ValueError("Evento incompatible")
        status = header["competitions"][0].get("status", {}).get("type", {}).get("name")
        if status in (
            "STATUS_CANCELED",
            "STATUS_CANCELLED",
            "STATUS_POSTPONED",
            "STATUS_SCHEDULED",
        ):
            return {}
        for play in box.get("plays") or []:
            if play.get("type", {}).get("text") == "Jumpball":
                play["type"]["text"] = "Jump Ball"
        capture_start(db, box, event, day, url, now)
        saved = db.execute(
            "SELECT start FROM dd_starts WHERE event=? AND day=?", (event, day)
        ).fetchone()
    if not saved:
        return {
            "inicio/"
            + event: day
            + " · inicio efectivo sin verificar, sin imputar demora"
        }
    start = parse(saved[0])
    if start > now:
        return {}
    rows = db.execute(
        """SELECT created FROM frozen_dd WHERE event=? AND day=?
        UNION ALL SELECT created FROM dd_revisions WHERE event=? AND day=?""",
        (event, day, event, day),
    )
    alerts = {}
    if not any(parse(row[0]) < start for row in rows):
        alerts["ausencia/" + event] = (
            day
            + " · sin captura previa al inicio efectivo "
            + start.isoformat()
            + (" (anterior al monitor)" if start < ACTIVE else "")
        )
    if now - start >= 36 * HOUR:
        n = db.execute(
            """SELECT count(*) FROM frozen_dd f LEFT JOIN dd_results r USING(player,event)
           WHERE f.event=? AND r.status IS NULL""",
            (event,),
        ).fetchone()[0]
        if n:
            alerts["pendientes/" + event] = (
                f"{n} sin resultado desde {start.isoformat()} (≥36 h)"
            )
    return alerts


def games(db, now, fetch=get):
    today = now.astimezone(EAST).date()
    alerts = {}
    candidates = {}
    for event, day in db.execute("""SELECT DISTINCT f.event,f.day FROM frozen_dd f
        LEFT JOIN dd_results r USING(player,event) WHERE r.status IS NULL"""):
        change = latest_change(db, event)
        if change:
            if change[0] != "RESCHEDULED":
                continue
            day = change[1]
        if day < today.isoformat():
            candidates[event] = (day, None)
    # Discover fixtures even when the daily workflow never ran.
    for offset in range(4):
        day = today - timedelta(days=offset)
        if day < ACTIVE.astimezone(EAST).date():
            break
        try:
            events = fetch(BASE + "/scoreboard?dates=" + day.strftime("%Y%m%d"))[
                "events"
            ]
            for item in events:
                if item["season"]["type"] not in (2, 3):
                    continue
                event = str(item["id"])
                stamp = parse(item["date"])
                if stamp.astimezone(EAST).date() != day or stamp > now:
                    continue
                state = item["status"]["type"]["name"]
                if state == "STATUS_SCHEDULED":
                    candidates.pop(event, None)
                    continue
                candidates[event] = (day.isoformat(), state)
        except Exception as exc:
            alerts["fuente/calendario/" + str(day)] = type(exc).__name__
    for event, (day, state) in candidates.items():
        try:
            alerts.update(inspect_game(db, event, day, now, state, fetch))
        except Exception as exc:
            alerts["fuente/acta/" + event] = type(exc).__name__
    return alerts


def api(path, payload=None, method="POST"):
    cmd = ["gh", "api", "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path]
    if payload is not None:
        cmd += ["-X", method, "--input", "-"]
    else:
        pages = []
        while True:
            page = json.loads(
                subprocess.check_output(
                    cmd[:-1] + [cmd[-1] + "&page=" + str(len(pages) + 1)], text=True
                )
            )
            pages.append(page)
            if len(page if isinstance(page, list) else page["workflow_runs"]) < 100:
                return pages
    raw = subprocess.check_output(cmd, input=json.dumps(payload), text=True)
    return json.loads(raw)


def executions(name, runs, now):
    alerts = {}
    done = sorted(
        (r for r in runs if r["status"] == "completed"),
        key=lambda r: r["created_at"],
        reverse=True,
    )
    if done and done[0]["conclusion"] != "success":
        alerts["ejecución/publicación/" + name] = done[0]["html_url"]
    floor = max(ACTIVE, now - 48 * HOUR)
    hour = floor.replace(minute=0, second=0, microsecond=0)
    available = sorted(
        (parse(r["created_at"]), r["id"], r) for r in runs if r["event"] == "schedule"
    )
    while hour <= now:
        minutes = (
            ([23] if hour.weekday() == 0 and hour.hour == 11 else [])
            if name == "weekly"
            else ([17, 41] if hour.hour in (15, 22) else [41])
        )
        for minute in minutes:
            slot = hour + timedelta(minutes=minute)
            if slot < floor:
                continue
            # Never consume a later scheduled slot for an earlier missing run.
            next_slot = slot + HOUR
            if name == "weekly":
                next_slot = slot + 2 * HOUR
            elif minute == 17:
                next_slot = hour.replace(minute=41)
            elif hour.hour in (14, 21):
                next_slot = (hour + HOUR).replace(minute=17)
            match = next((r for r in available if slot <= r[0] < next_slot), None)
            if match:
                available.remove(match)
            if now >= slot + 2 * HOUR and (
                not match or match[2]["conclusion"] != "success"
            ):
                alerts["cron/" + name + "/" + slot.isoformat()] = (
                    match[2]["html_url"]
                    if match
                    else "Sin ejecución programada completada (tolerancia 2 h)"
                )
        hour += HOUR
    return alerts


def close_due(now, path):
    return now.astimezone(EAST).date() >= date(2027, 4, 1) and not path.exists()


def collect(now):
    alerts = {}
    try:
        db = ledger()
    except Exception as exc:
        alerts["ledger"] = str(exc)[:180]
    else:
        alerts.update(games(db, now))
        db.close()
    summary = read("reports/operation/resumen.json")
    for name, errors in {
        "histórico": read("reports/operation/cobertura.json")["source_errors"],
        "NBA CDN": read("reports/operation/cdn.json")["issues"],
        "disponibilidad": summary["availability"]["errors"],
        "calendario diario": summary["schedule_errors"],
        "inicio semanal": read("reports/weekly/start_errors.json"),
    }.items():
        if errors:
            alerts["fuente/" + name] = (
                str(len(errors))
                + " incidencias · "
                + ", ".join(sorted(map(str, errors))[:6])
            )
    for name in ("jornada", "weekly"):
        since = (now - 50 * HOUR).strftime("%Y-%m-%dT%H:%M:%SZ")
        pages = api(
            f"actions/workflows/{name}.yml/runs?branch=main&per_page=100&created=%3E%3D{since}"
        )
        alerts.update(
            executions(name, [r for page in pages for r in page["workflow_runs"]], now)
        )
    if close_due(now, Path("reports/weekly/season_close.json")):
        alerts["cierre"] = (
            "Verificar manualmente el último partido regular NBA y los aplazados según README"
        )
    return alerts


def publish(alerts, now, request=api):
    issues = [
        i
        for page in request("issues?state=all&per_page=100")
        for i in page
        if "pull_request" not in i and i["title"] == TITLE
    ]
    if len(issues) > 1:
        raise ValueError("Hay más de un issue operativo")
    issue = issues[0] if issues else None
    if not issue and not alerts:
        return
    previous = {}
    history = ""
    if issue:
        current, history = issue["body"].split("\n## Historial\n", 1)
        previous = json.loads(current.split("~~~json\n")[1].split("\n~~~")[0])
        # Incomplete checks cannot establish recovery.
        for key, value in previous.items():
            if "monitor" in alerts or (
                key.startswith(("inicio/", "ausencia/", "pendientes/"))
                and (
                    "ledger" in alerts
                    or any(a.startswith("fuente/calendario/") for a in alerts)
                    or "fuente/acta/" + key.split("/")[-1] in alerts
                )
            ):
                alerts.setdefault(key, value)
    state = "open" if alerts else "closed"
    if alerts == previous and issue["state"] == state:
        return
    for key in sorted(previous.keys() | alerts.keys()):
        if previous.get(key) == alerts.get(key):
            continue
        label = (
            "Activa · " + alerts[key]
            if key in alerts
            else (
                "Fuera de ventana"
                if key.startswith(("cron/", "ausencia/"))
                else "Resuelta"
            )
        )
        history += f"- {now.isoformat()} · {key} · {label}\n"
    if len(history) > 40000 and issue:
        request(f"issues/{issue['number']}/comments", {"body": history[:40000]})
        history = history[40000:]
    body = (
        "## Alertas activas\n~~~json\n"
        + json.dumps(alerts, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n~~~\n## Historial\n"
        + history
    )
    if issue:
        request(f"issues/{issue['number']}", dict(body=body, state=state), "PATCH")
    else:
        request("issues", dict(title=TITLE, body=body))


if __name__ == "__main__":
    now = datetime.now(UTC)
    try:
        findings = collect(now)
    except Exception as exc:
        publish({"monitor": type(exc).__name__}, now)
        raise
    print(json.dumps(findings, ensure_ascii=False))
    publish(findings, now)
