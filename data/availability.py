"""Pregame evidence only. No participation estimates or changes to DD scoring."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import re
import subprocess

import requests
from nba_api.stats.static.teams import get_teams
from data.nba_players import normalize_name
from data.prospective import EAST
from engine.daily import BASE, code

STATES = ("Available", "Probable", "Questionable", "Doubtful", "Out", "Unknown")
PDF = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_%Y-%m-%d_%I_%M%p.pdf"
TEAMS = {t["full_name"]: t["abbreviation"] for t in get_teams()}
TEAMS["LA Clippers"] = "LAC"


def normalize(value):
    return next(
        (s for s in STATES if s.casefold() == str(value).strip().casefold()), "Unknown"
    )


def instant(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Missing timezone")
    return t


def parse_pdf(text, published):
    stamp = re.search(r"Injury Report:\s*(\d+/\d+/\d+\s+\d+:\d+ [AP]M)", text)
    if not stamp or datetime.strptime(
        stamp[1], "%m/%d/%y %I:%M %p"
    ) != published.replace(tzinfo=None):
        raise ValueError("NBA publication mismatch")
    day = pair = team = None
    records = {}
    for line in text.splitlines():
        line = line.strip()
        date = re.match(r"(\d{2}/\d{2}/\d{4})\s+", line)
        if date:
            day = datetime.strptime(date[1], "%m/%d/%Y").date().isoformat()
            pair = team = None
        game = re.search(r"\b([A-Z]{3}@[A-Z]{3})\b", line)
        if game:
            pair = game[1]
            team = None
            line = line[game.end() :].strip()
        if not day or not pair:
            continue
        for label, abbr in TEAMS.items():
            if line.startswith(label + " ") or line == label:
                team = abbr
                line = line[len(label) :].strip()
                break
        if not team or team not in pair.split("@"):
            continue
        m = re.match(
            r"([^,]+),\s+(.+?)\s{2,}(Available|Probable|Questionable|Doubtful|Out|Unknown)\b",
            line,
        )
        if m:
            key = (day, pair, team, normalize_name(m[2] + " " + m[1]))
            records[key] = m[3] if key not in records else "Unknown"
    if not records:
        raise ValueError("No NBA status rows parsed")
    return records


def nba_report():
    now = datetime.now(EAST)
    quarter = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    # NBA issues quarter-hour bulletins. Validate the actual PDF header.
    for offset in range(5):
        published = quarter - timedelta(minutes=15 * offset)
        url = published.strftime(PDF)
        response = requests.get(url, timeout=9)
        if response.status_code == 404:
            continue
        response.raise_for_status()
        if not response.content.startswith(b"%PDF"):
            continue
        text = subprocess.run(
            ["pdftotext", "-layout", "-", "-"],
            input=response.content,
            stdout=subprocess.PIPE,
            check=True,
            timeout=12,
        ).stdout.decode()
        return parse_pdf(text, published), dict(
            source="NBA",
            url=url,
            published=published.isoformat(),
            queried=datetime.now(EAST).isoformat(),
        )
    raise ValueError("No recent NBA bulletin")


def injury_index():
    response = requests.get(BASE + "/injuries", timeout=10)
    response.raise_for_status()
    result = {}
    queried = datetime.now(EAST).isoformat()
    for team in response.json()["injuries"]:
        for item in team["injuries"]:
            athlete = item["athlete"]
            ids = {
                m[1]
                for link in athlete.get("links", [])
                if (m := re.search(r"/_/id/(\d+)(?:/|$)", link["href"]))
            }
            if athlete.get("id"):
                ids.add(str(athlete["id"]))
            if len(ids) == 1:
                key = (str(team["id"]), ids.pop(), item["date"], item["status"])
                result[key] = (item.get("shortComment") or "", queried)
    return result


def mentions_fixture(comment, tip, rival):
    # ESPN can repeat a previous opponent's injury entry on the next game's page.
    day = instant(tip).astimezone(EAST).strftime("%A")
    for field in ("name", "location", "displayName"):
        token = rival.get(field)
        if not token or token in ("LA", "Los Angeles"):
            continue
        if re.search(
            rf"\b{day}(?:['’]s game)? (?:against|at|versus|vs\.?) (?:the )?{re.escape(token)}\b",
            comment,
            re.I,
        ):
            return True
    return False


def espn_report(game, index=None):
    url = BASE + "/summary?event=" + game["game_id"]
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()
    header = data["header"]
    (fixture,) = header["competitions"]
    sides = {
        c["homeAway"].upper(): str(c["team"]["id"]) for c in fixture["competitors"]
    }
    if (
        str(header["id"]) != game["game_id"]
        or str(fixture["id"]) != game["game_id"]
        or fixture["status"]["type"]["name"] != "STATUS_SCHEDULED"
        or instant(fixture["date"]) != instant(game["scheduled_at"])
        or set(sides.values()) != {game["team_id"], game["opponent_id"]}
        or sides.get(game["location"]) != game["team_id"]
    ):
        raise ValueError("ESPN fixture mismatch")
    queried = datetime.now(EAST).isoformat()
    records = defaultdict(list)
    teams = {str(c["team"]["id"]): c["team"] for c in fixture["competitors"]}
    for t in data.get("injuries") or []:
        tid = str(t["team"]["id"])
        if tid not in teams:
            continue
        rival = teams[next(k for k in teams if k != tid)]
        for item in t.get("injuries") or []:
            key = (tid, str(item["athlete"]["id"]))
            entry = (index or {}).get((*key, item.get("date"), item.get("status")))
            if not entry or not mentions_fixture(entry[0], fixture["date"], rival):
                continue
            records[key].append(
                dict(
                    source="ESPN",
                    url=url,
                    tip=fixture["date"],
                    index_url=BASE + "/injuries",
                    index_queried=entry[1],
                    published=item.get("date"),
                    queried=queried,
                    raw=item.get("status"),
                    return_date=(item.get("details") or {}).get("returnDate"),
                )
            )
    return records


def capture(games):
    now = datetime.now(EAST)
    data = dict(nba={}, bulletin=None, espn={}, errors={}, started=now.isoformat())
    tasks = {}
    with ThreadPoolExecutor(5) as pool:
        tasks["NBA"] = pool.submit(nba_report)
        try:
            index = injury_index()
        except Exception as exc:
            data["errors"]["ESPN"] = str(exc)[:220]
            index = {}
        for game in games:
            try:
                if (
                    now < instant(game["scheduled_at"]) <= now + timedelta(hours=48)
                    and game["game_id"] not in tasks
                ):
                    tasks[game["game_id"]] = pool.submit(espn_report, game, index)
            except (TypeError, KeyError, ValueError, AttributeError):
                continue
        for key, job in tasks.items():
            try:
                if key == "NBA":
                    data["nba"], data["bulletin"] = job.result()
                else:
                    data["espn"][key] = job.result()
            except Exception as exc:
                data["errors"][key] = str(exc)[:220]
    return data


def resolve(player, data, now):
    game = player.get("next_game") or {}
    out = dict(status="Unknown", source=None, evidence=[], reason="UNVERIFIED_IDENTITY")
    if (
        player.get("identity_status") != "VERIFIED"
        or not player.get("nba_player_id")
        or not player.get("espn_player_id")
    ):
        return out
    out["reason"] = "UNVERIFIED_FIXTURE"
    if not game.get("scheduled_at") or game.get("team_id") != player.get(
        "espn_team_id"
    ):
        return out
    tip = instant(game["scheduled_at"])
    if tip <= now or tip.astimezone(EAST).date().isoformat() != game["game_date"]:
        return out
    team = player["team"]
    if code({"abbreviation": game["team_abbreviation"]}) != team or game[
        "location"
    ] not in ("HOME", "AWAY"):
        return out
    opponent = code({"abbreviation": game["opponent_abbreviation"]})
    pair = (
        opponent + "@" + team if game["location"] == "HOME" else team + "@" + opponent
    )
    key = (game["game_date"], pair, team, normalize_name(player["full_name"]))
    raw = data["nba"].get(key)
    items = []
    if raw:
        items.append(dict(data["bulletin"], raw=raw))
    items.extend(
        data["espn"]
        .get(game["game_id"], {})
        .get((game["team_id"], player["espn_player_id"]), [])
    )
    out["reason"] = "NO_APPLICABLE_REPORT"
    for item in items:
        try:
            published = instant(item["published"])
            queried = instant(item["queried"])
            if not published <= queried <= now < tip:
                continue
            if item["source"] == "ESPN" and (
                not published <= instant(item["index_queried"]) <= queried
                or instant(item["tip"]) != tip
                or tip - published > timedelta(hours=48)
                or (item.get("return_date") or "9999")[:10] <= game["game_date"]
            ):
                continue
        except (TypeError, KeyError, AttributeError, ValueError):
            continue
        out["evidence"].append(dict(item, status=normalize(item["raw"])))
    # Use the latest statement per source. NBA has priority for the named game.
    for source in ("NBA", "ESPN"):
        matches = [r for r in out["evidence"] if r["source"] == source]
        if not matches:
            continue
        latest = max(instant(r["published"]) for r in matches)
        statuses = {r["status"] for r in matches if instant(r["published"]) == latest}
        if len(statuses) != 1 or "Unknown" in statuses:
            out["reason"] = "AMBIGUOUS_REPORT"
            return out
        status = statuses.pop()
        return dict(
            status=status,
            source=source,
            evidence=out["evidence"],
            reason=None,
            conflict=any(
                r["status"] not in (status, "Unknown") for r in out["evidence"]
            ),
        )
    return out


def apply_report(row, data, now):
    """Attach source evidence after scoring. Neither engine receives an injury feature."""
    p = row["player"]
    try:
        report = resolve(p, data, now)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        report = dict(
            status="Unknown", source=None, evidence=[], reason="INVALID_CONTEXT"
        )
    row["availability_report"] = report
    row["availability"] = report["status"]
    if "UNKNOWN" in row["warnings"]:
        row["warnings"].remove("UNKNOWN")
    if report["status"] != "Available":
        row["warnings"].append(report["status"].upper())
    if report.get("conflict"):
        row["warnings"].append("AVAILABILITY_CONFLICT")


def capture_snapshot(db, snapshot):
    import json

    games = []
    for (context,) in db.execute(
        "SELECT context FROM dd_snapshot WHERE snapshot=?", (snapshot,)
    ):
        try:
            game = json.loads(context).get("next_game")
            if game:
                games.append(game)
        except (ValueError, AttributeError, TypeError):
            continue
    return capture(games)
