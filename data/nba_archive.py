"""Índice externo de apariciones y actas finales independientes de ESPN."""

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from data.history_sources import nba_page
from engine.outlook import CUP

SOURCE = "https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores"
BOX = "https://www.nba.com/game/{}/box-score"
FIELDS = ("points", "assists", "reboundsTotal", "steals", "blocks")


def dd(stats):
    values = [float(stats[k]) for k in FIELDS]
    if min(values) < 0 or not all(v.is_integer() for v in values):
        raise ValueError("Estadística negativa")
    return int(sum(v >= 10 for v in values) >= 2)


def load_archive(path, ids, cutoff, *, dual=False):
    players = defaultdict(dict)
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        labels = next(reader)
        cols = [
            labels.index(c)
            for c in (
                "personId",
                "gameId",
                "gameDateTimeEst",
                "gameType",
                "playerteamId",
                "opponentteamId",
                "home",
                "numMinutes",
                "comment",
                *FIELDS,
            )
        ]
        for row in reader:
            if row[cols[0]] not in ids:
                continue
            pid, gid, stamp, kind, team, opp, home, minutes, comment, *values = (
                row[i] for i in cols
            )
            gid = gid.zfill(10)
            day = stamp[:10]
            if (
                gid[:3] not in ("002", "004")
                or not "2003-10-01" <= day <= cutoff
                or day in CUP
                or (not minutes and not any(float(v or 0) for v in values))
                or (not team and minutes == "0")
                or comment.startswith(("DNP", "DND", "NWT"))
                or home not in ("0", "1")
            ):
                continue
            if kind not in (
                "Regular Season",
                "Playoffs",
                "NBA Emirates Cup",
            ) or not all(values):
                continue
            if gid in players[pid]:
                raise ValueError(f"Duplicado NBA {gid} {pid}")
            stats = dict(zip(FIELDS,values))
            players[pid][gid] = (
                day,
                int(float(team or 0)),
                int(float(opp or 0)),
                "HOME" if home == "1" else "AWAY",
                dd(stats),
                *((int(sum(float(stats[k])>=10 for k in FIELDS[:3])>=2),) if dual else ()),
            )
    return players


def box(gid):
    path = Path(".career/nba") / f"{gid}.json"
    if path.exists():
        return json.loads(path.read_text())
    game = nba_page(f"game/{gid}/box-score")["game"]
    if game["gameId"] != gid or game["gameStatus"] != 3:
        raise ValueError("Acta sin finalizar")
    day = datetime.strptime(game["gameCode"][:8], "%Y%m%d").date().isoformat()
    records = {}
    for side, other in (("home", "away"), ("away", "home")):
        for p in game[side + "Team"]["players"]:
            stats = p["statistics"]
            if (
                not stats.get("minutes")
                or p.get("played") == "0"
                or p.get("comment", "").startswith(("DNP", "DND", "NWT"))
            ):
                continue
            records[str(p["personId"])] = [
                day,
                game[side + "TeamId"],
                game[other + "TeamId"],
                side.upper(),
                dd(stats),
            ]
    if not records:
        raise ValueError("Sin participantes")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records))
    return records


def fetch_boxes(gids):
    def safe(gid):
        try:
            return gid, box(gid)
        except Exception as e:
            return gid, {"error": str(e)[:120]}

    with ThreadPoolExecutor(5) as pool:
        return dict(pool.map(safe, sorted(set(gids))))


def schedule(path, cutoff):
    games = {}
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            gid = r["gameId"].zfill(10)
            day = r["gameDateTimeEst"][:10]
            if (
                gid[:3] not in ("002", "004")
                or not "2003-10-01" <= day <= cutoff
                or day in CUP
            ):
                continue
            if r["hometeamId"] and r["awayteamId"]:
                games[(day, int(r["hometeamId"]), int(r["awayteamId"]))] = gid
    return games


def audit(db, cutoff, archive, fixtures, download=True):
    """Solo actas NBA finales pueden añadir, corregir o excluir observaciones."""
    ids = {
        str(n): p
        for n, p in db.execute(
            """SELECT nba_player_id,espn_player_id FROM active_inventory
       WHERE snapshot_date=(SELECT max(snapshot_date) FROM active_inventory) AND nba_player_id IS NOT NULL AND espn_player_id IS NOT NULL"""
        )
    }
    from nba_api.stats.static.teams import get_teams

    official = {t["abbreviation"]: t["id"] for t in get_teams()}
    teams = {i: official[abbr] for i, abbr in db.execute("SELECT id,code FROM dd_team")}
    reverse = {v: k for k, v in teams.items()}
    raw = defaultdict(dict)
    lookup = {v: k for k, v in fixtures.items()}
    for r in db.execute("SELECT * FROM player_games WHERE game_date<=?", (cutoff,)):
        t, o = teams[r["team_id"]], teams[r["opponent_id"]]
        d = r["game_date"]
        gid = fixtures.get((d, t, o) if r["location"] == "HOME" else (d, o, t))
        raw[r["espn_player_id"]][gid or d] = r
    goals = set()
    for n, p in ids.items():
        g = archive.get(n, {})
        if g:
            goals.add(min(g, key=g.get))
        goals.update(k for k in g if k not in raw[p] or g[k][-1] != raw[p][k]["dd"])
        goals.update(k for k in raw[p] if k in lookup and k not in g)
    latest = max((gid[3:5] for gid in lookup if gid.startswith("002")), default=None)
    if latest:
        goals.update(gid for gid in lookup if gid[3:5] == latest)
    for n, p in ids.items():
        if raw[p]:
            earliest = min(raw[p], key=lambda k: raw[p][k]["game_date"])
            if earliest in lookup:
                goals.add(earliest)
    if download:
        failures = [
            gid for gid, value in fetch_boxes(goals).items() if "error" in value
        ]
        if failures:
            raise ValueError(
                f"Actas pendientes, conservar auditoría anterior: {failures[:8]}"
            )
    boxes = {
        f.stem: json.loads(f.read_text())
        for f in Path(".career/nba").glob("*.json")
        if f.stem in lookup
    }
    for n, p in ids.items():
        g = archive.get(n, {})
        history = raw[p]
        first = min(g, key=g.get) if g else None
        compared = 0
        changes = []
        debut = None
        excluded = set()
        db.execute(
            "DELETE FROM official_review WHERE espn_player_id=? AND game_date<=?",
            (p, cutoff),
        )
        for gid in sorted(
            g.keys() | history.keys(), key=lambda k: lookup.get(k, ("9999",))[0]
        ):
            if gid not in lookup:
                continue
            day, h, a = lookup[gid]
            r = history.get(gid)
            ext = g.get(gid)
            nba = boxes.get(gid, {}).get(n)
            if ext and r and ext[-1] == r["dd"] and ext[3] == r["location"]:
                compared += 1
            if not nba:
                # Ausencia aislada no basta. Exigir dos fuentes y exceso contra el total publicado.
                if not r or ext or gid not in boxes or r["dd"] or len(boxes[gid]) < 10:
                    continue
                check = db.execute(
                    """SELECT observed_games,expected_games FROM season_coverage WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?""",
                    (p, r["season_end"], r["season_type"], cutoff),
                ).fetchone()
                original = db.execute(
                    "SELECT count(*) FROM player_games WHERE espn_player_id=? AND season_end=? AND season_type=? AND game_date<=?",
                    (p, r["season_end"], r["season_type"], cutoff),
                ).fetchone()[0]
                if check and check[1] is not None and original <= check[1]:
                    continue
                if {v[1] for v in boxes[gid].values()} != {h, a}:
                    continue
                action = "EXCLUDE"
                excluded.add(r["event_id"])
                t, o, loc, value = r["team_id"], r["opponent_id"], r["location"], None
            else:
                d, t, o, loc, value = nba
                if (
                    d != day
                    or d > cutoff
                    or (t, o) != ((h, a) if loc == "HOME" else (a, h))
                    or t not in reverse
                    or o not in reverse
                ):
                    continue
                t, o = reverse[t], reverse[o]
                if r and (r["team_id"], r["opponent_id"], r["location"]) != (t, o, loc):
                    continue
                shifted = False
                if not r and ext:
                    # Un mismo duelo fechado en días adyacentes no es otra aparición.
                    adjacent = [
                        x
                        for key, x in history.items()
                        if key not in lookup
                        and (x["team_id"], x["opponent_id"], x["location"], x["dd"])
                        == (t, o, loc, value)
                        and abs(
                            (
                                datetime.fromisoformat(x["game_date"])
                                - datetime.fromisoformat(day)
                            ).days
                        )
                        == 1
                    ]
                    if len(adjacent) == 1:
                        r = adjacent[0]
                        shifted = True
                if not r and (
                    not ext
                    or ext[0] != day
                    or list(ext[3:]) != [loc, value]
                    or any(x["game_date"] == day for x in history.values())
                ):
                    continue
                action = "ADD" if not r else "MATCH" if r["dd"] == value else "CORRECT"
                if action in ("ADD", "CORRECT") and (not ext or ext[-1] != value):
                    continue
                if (
                    first
                    and day <= (debut or g[first][0])
                    and not any(
                        x["game_date"] < day and x["event_id"] not in excluded
                        for x in history.values()
                    )
                ):
                    first = gid
                    debut = day
            event = r["event_id"] if r else "NBA:" + gid
            year = 2001 + int(gid[3:5])
            phase = "REGULAR" if gid.startswith("002") else "PLAYOFFS"
            if r and (year, phase) != (r["season_end"], r["season_type"]):
                continue
            db.execute(
                "INSERT OR REPLACE INTO official_review VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (p, int(n), gid, day, year, phase, t, o, loc, value, action, event),
            )
            if action == "MATCH" and shifted:
                changes.append(["DATE", gid, day, event])
            if action != "MATCH":
                changes.append([action, gid, day, event])
        db.execute(
            "INSERT OR REPLACE INTO archive_check VALUES (?,?,?,?,?,?,?)",
            (
                p,
                cutoff,
                debut,
                first,
                len(g) if g else None,
                compared,
                json.dumps(changes),
            ),
        )
    db.commit()


def audit_files(db, cutoff, folder):
    """Los dos CSV de la misma edición se conservan localmente para repetir el corte."""
    import hashlib

    path = Path(folder)
    sources = {}
    for name in ("PlayerStatistics.csv", "Games.csv"):
        with (path / name).open("rb") as file:
            sources[name] = hashlib.file_digest(file, "sha256").hexdigest()
    ids = {
        str(n)
        for n, in db.execute(
            "SELECT nba_player_id FROM active_inventory WHERE nba_player_id IS NOT NULL"
        )
    }
    archive = load_archive(path / "PlayerStatistics.csv", ids, cutoff)
    games = schedule(path / "Games.csv", cutoff)
    if not archive or not games:
        raise ValueError("Faltan referencias históricas")
    audit(db, cutoff, archive, games)
    return sources
