"""Captura reproducible de perfiles, referencias y próximos partidos."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import requests
from data.game_schedule import scheduled_contexts
from engine.daily import BASE, get
from engine.outlook import totals


def nba_page(path):
    response = requests.get("https://www.nba.com/" + path, timeout=25)
    response.raise_for_status()
    raw = response.text.split('id="__NEXT_DATA__" type="application/json">', 1)[
        1
    ].split("</script>", 1)[0]
    return json.loads(raw)["props"]["pageProps"]


def profile(p):
    page = nba_page(f"player/{p['PERSON_ID']}/{p['PLAYER_SLUG']}")
    if "player" not in page:
        page = nba_page(f"player/{p['PERSON_ID']}")
    if "player" not in page:
        # NBA.com puede redirigir a una ficha afiliada. Solo contrastar la fecha civil.
        info = next(
            i for i in page["stats"]["resultSets"] if i["name"] == "CommonPlayerInfo"
        )
        bio = dict(zip(info["headers"], info["rowSet"][0], strict=True))
        if bio["PERSON_ID"] != p["PERSON_ID"]:
            raise ValueError("ID de ficha afiliada inconsistente")
        return dict(birth=bio["BIRTHDATE"][:10], team=p["TEAM_ID"], games=[])
    data = page["player"]
    info = data["info"]
    if info["PERSON_ID"] != p["PERSON_ID"]:
        raise ValueError("ID NBA inconsistente")
    games = []
    for g in data.get("gameLogs") or []:
        if g.get("Player_ID") != info["PERSON_ID"] or not g.get("WL"):
            continue
        stats = [g.get(k) for k in ("PTS", "REB", "AST", "STL", "BLK")]
        if all(isinstance(v, int) and v >= 0 for v in stats):
            games.append(
                [
                    g["GAME_DATE"],
                    g["MATCHUP"],
                    int(sum(v >= 10 for v in stats) >= 2),
                    g["Game_ID"],
                ]
            )
    return dict(birth=info["BIRTHDATE"][:10], team=info["TEAM_ID"], games=games)


def previous_identities(db, rosters, day):
    """Reuse verified links only for unchanged ESPN identity, birth date and team."""
    from data.nba_players import normalize_name

    if (
        db is None
        or not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='dd_snapshot'"
        ).fetchone()
    ):
        return {}
    current = {
        str(a["id"]): (tid, a) for tid, r in rosters.items() for a in r["athletes"]
    }
    verified = {}
    seen = set()
    for raw, stamp in db.execute(
        """SELECT context,snapshot FROM dd_snapshot
        WHERE snapshot<=?
        ORDER BY snapshot DESC""",
        (day.isoformat(),),
    ):
        p = json.loads(raw)
        pid = p["espn_player_id"]
        if pid not in current or pid in seen:
            continue
        seen.add(pid)
        if p["identity_status"] != "VERIFIED":
            continue
        tid, a = current[pid]
        if (
            not p.get("birth_date")
            or p["birth_date"] != (a.get("dateOfBirth") or "")[:10]
            or p["espn_team_id"] != tid
            or not p.get("first_year")
            or normalize_name(p["full_name"])
            != normalize_name(a.get("fullName") or a["displayName"])
        ):
            continue
        identity = p.get("nba_identity") or {}
        verified[pid] = dict(
            PERSON_ID=p["nba_player_id"],
            TEAM_ID=p["nba_team_id"],
            PLAYER_FIRST_NAME=identity.get("first_name", p["full_name"]),
            PLAYER_LAST_NAME=identity.get("last_name", ""),
            FROM_YEAR=p["first_year"] - 1,
            previous=p.get("identity_reference") or identity.get("snapshot", stamp),
            birth=p["birth_date"],
            espn=pid,
        )
    return verified


def capture(day, db=None):
    teams = [
        r["team"] for r in get(BASE + "/teams")["sports"][0]["leagues"][0]["teams"]
    ]
    if len(set(t["id"] for t in teams)) != 30:
        raise ValueError("Inventario de equipos incompleto")
    errors = {}

    def safe(pair):
        key, func = pair
        try:
            return key, func()
        except (
            StopIteration,
            ValueError,
            IndexError,
            TypeError,
            KeyError,
            requests.RequestException,
        ) as exc:
            errors[key] = str(exc)[:160]
            return key, None

    with ThreadPoolExecutor(6) as pool:
        rosters = dict(
            pool.map(
                safe,
                [
                    (t["id"], lambda t=t: get(f"{BASE}/teams/{t['id']}/roster"))
                    for t in teams
                ],
            )
        )
        if not all(r and r.get("athletes") for r in rosters.values()):
            raise ValueError("Faltan plantillas ESPN")
        prior = previous_identities(db, rosters, day)

        def directory():
            nba = [p for p in nba_page("players")["players"] if p["ROSTER_STATUS"] == 1]
            if len({p["TEAM_ID"] for p in nba}) != 30:
                raise ValueError("Inventario NBA incompleto")
            return nba

        _, nba = safe(("nba_directory", directory))
        mode = "NBA.com" if nba else "ESPN + verified SQLite links"
        if not nba:
            nba = list(prior.values())
        upcoming = {}
        calendar = {}
        for i in range(30):
            target = day + timedelta(days=i)
            board = get(f"{BASE}/scoreboard?dates={target:%Y%m%d}")
            calendar[target.isoformat()] = sorted({
                str(side["team"]["id"])
                for event in board["events"]
                for contest in event["competitions"]
                for side in contest["competitors"]
            })
            for tid, events in scheduled_contexts(board).items():
                upcoming.setdefault(tid, events[0])
            if len(upcoming) == 30:
                break
        ids = [a["id"] for r in rosters.values() for a in r["athletes"]]
        jobs = [
            ("nba" + str(p["PERSON_ID"]), lambda p=p: profile(p))
            for p in nba
            if "previous" not in p
        ]
        jobs.extend(("espn" + pid, lambda pid=pid: totals(pid)) for pid in ids)
        refs = dict(pool.map(safe, jobs))
    by_nba = {v["PERSON_ID"]: v for v in prior.values()}
    for player in nba:
        n = player["PERSON_ID"]
        old = by_nba.get(n)
        if old and not refs.get(f"nba{n}") and old["TEAM_ID"] == player["TEAM_ID"]:
            refs[f"nba{n}"] = dict(
                team=old["TEAM_ID"],
                birth=old["birth"],
                games=[],
                previous=old["previous"],
                espn=old["espn"],
            )
    return dict(
        directory=mode,
        day=day.isoformat(),
        teams=teams,
        nba=nba,
        rosters=rosters,
        upcoming=upcoming,
        calendar=calendar,
        refs=refs,
        errors=errors,
    )
