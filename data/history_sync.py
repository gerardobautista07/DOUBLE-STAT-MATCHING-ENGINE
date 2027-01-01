"""Importación incremental de apariciones DD, sin sustituir observaciones en conflicto."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import sqlite3

from data.history_store import connect_history, save_inventory, store_season
from data.history_profiles import init_profiles, parse_rosters, save_profiles
from data.nba_players import build_active_identity_inventory, normalize_name
from engine.daily import code, ET, REG, PLAY
from engine.outlook import archive, boxes

SCHEMA = """
CREATE TABLE IF NOT EXISTS dd_snapshot(
 snapshot TEXT NOT NULL, cutoff TEXT NOT NULL, candidate_key TEXT NOT NULL,
 context TEXT NOT NULL, status TEXT NOT NULL, debut TEXT, audit TEXT NOT NULL,
 PRIMARY KEY(snapshot,candidate_key));
CREATE TABLE IF NOT EXISTS hoopr_import(
 athlete TEXT, year INTEGER, through_day TEXT, PRIMARY KEY(athlete,year));
CREATE TABLE IF NOT EXISTS dd_team(id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS dd_issue(
 athlete TEXT, year INTEGER, event TEXT, reason TEXT,
 PRIMARY KEY(athlete,year,event,reason));
CREATE TABLE IF NOT EXISTS nba_dd_check(
 athlete TEXT,event TEXT,nba_game TEXT,checked TEXT,matched INTEGER,
 PRIMARY KEY(athlete,event,checked));
"""


def inventory(db, src):
    snapshot = src["day"]
    init_profiles(db)
    db.executescript(SCHEMA)
    nba = {p["PERSON_ID"]: p for p in src["nba"]}
    teams = {t["id"]: t for t in src["teams"]}
    names = [
        dict(
            id=i,
            full_name=(p["PLAYER_FIRST_NAME"] + " " + p["PLAYER_LAST_NAME"]).strip(),
            first_name=p["PLAYER_FIRST_NAME"],
            last_name=p["PLAYER_LAST_NAME"],
        )
        for i, p in nba.items()
    ]
    roster_positions = {}
    espn = []
    for tid, r in src["rosters"].items():
        for a in r["athletes"]:
            roster_positions[tid, a["id"]] = (a.get("position") or {}).get("abbreviation")
            name = a.get("fullName") or a["displayName"]
            espn.append(
                dict(
                    name=name,
                    normalized_name=normalize_name(name),
                    espn_id=a["id"],
                    espn_team_id=tid,
                    espn_team_name=teams[tid]["displayName"],
                    espn_abbreviation=teams[tid]["abbreviation"],
                )
            )
    candidates = build_active_identity_inventory(names, espn)
    profiles, issues = parse_rosters(src["rosters"].items(), candidates, snapshot)
    bios = {p["espn_player_id"]: p["birth_date"] for p in profiles}
    for c in candidates:
        n, p = c["nba_player_id"], c["espn_player_id"]
        official = src["refs"].get(f"nba{n}") or {}
        if n and not p:
            c["nba_team_id"] = nba[n]["TEAM_ID"]
            c["espn_team_id"] = next(
                (k for k, t in teams.items() if code(t) == nba[n]["TEAM_ABBREVIATION"]),
                None,
            )
        if official.get("previous") and official["espn"] != p:
            official = {}
        if n and p and official.get("birth") and bios.get(p):
            c["identity_status"] = (
                "VERIFIED"
                if (
                    official["birth"] == bios[p]
                    and official["team"] == nba[n]["TEAM_ID"] == c["nba_team_id"]
                )
                else "IDENTITY_CONFLICT"
            )
        if official.get("previous"):
            c["identity_reference"]=official["previous"]
        if n and c["identity_status"] == "VERIFIED" and nba[n]["PLAYER_LAST_NAME"]:
            first, last = nba[n]["PLAYER_FIRST_NAME"], nba[n]["PLAYER_LAST_NAME"]
            c["nba_identity"] = dict(id=n, first_name=first, last_name=last,
                full_name=f"{first} {last}", source="https://www.nba.com/players",
                snapshot=nba[n].get("previous",snapshot))
        tid = c["espn_team_id"]
        c.update(
            roster_position=roster_positions.get((tid, p)) if c["identity_status"] == "VERIFIED" else None,
            birth_date=bios.get(p) or official.get("birth"),
            team=code(teams[tid]) if tid else None,
            next_game=src["upcoming"].get(tid),
            rotation_calendar={d: tid in ids for d, ids in src.get("calendar", {}).items()},
            first_year=int(nba[n]["FROM_YEAR"]) + 1 if n else None,
        )
    save_inventory(db, snapshot, candidates)
    save_profiles(db, profiles)
    with db:
        db.executemany(
            "INSERT OR REPLACE INTO dd_team VALUES (?,?)",
            [(i, code(t)) for i, t in teams.items()],
        )
    return candidates


def to_record(pid, y, g, teams):
    t, o = g["team_id"], g["opponent_team_id"]
    if (
        not g["game_id"]
        or t == o
        or teams.get(t) != g["team"]
        or teams.get(o) != g["opponent"]
        or g["location"] not in ("HOME", "AWAY")
        or g["season"] != f"{y-1}-{y%100:02}"
    ):
        raise ValueError("Evento, equipo, temporada o sede inválidos")
    return dict(
        espn_player_id=pid,
        event_id=g["game_id"],
        season_end=y,
        season_type={REG: "REGULAR", PLAY: "PLAYOFFS"}[g["season_type"]],
        game_date=g["game_date"],
        game_timestamp=g["game_date_time"],
        team_id=t,
        opponent_id=o,
        location=g["location"],
        dd=g["dd"],
        source="ESPN_BOXSCORE",
    )


def import_year(db, ids, y, day, year, refresh=True):
    cutoff = (day - timedelta(days=1)).isoformat()
    loaded = {
        r[0]
        for r in db.execute(
            "SELECT athlete FROM hoopr_import WHERE year=? AND through_day>=?",
            (y, cutoff if y == year else f"{y}-10-11"),
        )
    }
    pending = ids - loaded
    if not pending:
        return
    teams = dict(db.execute("SELECT id,code FROM dd_team"))
    issues = []
    rows, _ = archive(
        pending, day, y, sources=[boxes(y, refresh and y == year)], issues=issues
    )
    for pid, events in rows.items():
        groups = defaultdict(list)
        seen = set()
        for g in events:
            try:
                rec = to_record(pid, y, g, teams)
                if rec["event_id"] in seen:
                    raise ValueError("Evento duplicado")
                seen.add(rec["event_id"])
                groups[rec["season_type"]].append(rec)
            except (ValueError, KeyError) as e:
                issues.append((pid, g["game_id"], str(e)))
        for kind, batch in groups.items():
            try:
                # Conservar partidos completados previamente con el box score de ESPN.
                batch.extend(
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM player_games WHERE espn_player_id=? AND season_end=? AND season_type=? AND game_date<=?",
                        (pid, y, kind, cutoff),
                    )
                    if r["event_id"] not in seen
                )
                store_season(db, pid, y, kind, cutoff, batch)
            except (ValueError, sqlite3.IntegrityError) as e:
                issues.append((pid, kind, str(e)))
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO dd_issue VALUES (?,?,?,?)",
            [(pid, y, gid, msg) for pid, gid, msg in issues],
        )
        db.executemany(
            "INSERT OR REPLACE INTO hoopr_import VALUES (?,?,?)",
            [(pid, y, cutoff) for pid in pending],
        )


def verify_nba(db, pid, official, rows, teams, cutoff):
    by_day = {r["game_date"]: r for r in rows}
    checks = {}
    for raw, matchup, dd, gid in official.get("games", []):
        dt = datetime.strptime(raw, "%b %d, %Y").date().isoformat()
        if dt > cutoff or not gid.startswith(("002", "004")):
            continue
        r = by_day.get(dt)
        if not r:
            checks["missing:" + gid] = (gid, False)
            continue
        sep = " vs. " if r["location"] == "HOME" else " @ "
        match = teams[r["team_id"]] + sep + teams[r["opponent_id"]]
        checks[r["event_id"]] = (
            gid,
            matchup == match
            and dd == r["dd"]
            and (gid.startswith("004") == (r["season_type"] == "PLAYOFFS")),
        )
    # La ficha y el acta del mismo partido son una única verificación.
    for r in db.execute(
        """SELECT event_id,gid,dd,game_date FROM official_review
        WHERE espn_player_id=? AND action!='EXCLUDE' AND game_date<=?""",
        (pid, cutoff),
    ):
        event = by_day.get(r["game_date"])
        if event is None or event["event_id"] != r["event_id"]:
            continue
        ok = r["dd"] == event["dd"]
        if r["event_id"] in checks:
            ok = ok and checks[r["event_id"]] == (r["gid"], True)
        checks[r["event_id"]] = (r["gid"], ok)
    db.executemany(
        "INSERT OR REPLACE INTO nba_dd_check VALUES (?,?,?,?,?)",
        [(pid, event, gid, cutoff, int(ok)) for event, (gid, ok) in checks.items()],
    )
    return sum(ok for _, ok in checks.values()), sum(
        not ok for _, ok in checks.values()
    )


def review(db, src, candidates):
    snapshot = src["day"]
    cutoff = (date.fromisoformat(snapshot) - timedelta(days=1)).isoformat()
    teams = dict(db.execute("SELECT id,code FROM dd_team"))
    db.execute("DELETE FROM dd_snapshot WHERE snapshot=?", (snapshot,))
    # Retain previously observed NBA evidence on transient provider failures.
    for c in candidates:
        pid, n = c["espn_player_id"], c["nba_player_id"]
        key = f"NBA:{n}" if n else f"ESPN:{pid}"
        official = src["refs"].get(f"nba{n}") or {}
        rows = list(
            db.execute(
                """SELECT * FROM effective_player_games WHERE espn_player_id=?
             AND game_date<=? ORDER BY game_date""",
                (pid, cutoff),
            )
        )
        db.execute(
            "DELETE FROM season_coverage WHERE espn_player_id=? AND cutoff=?",
            (pid, cutoff),
        )
        observed = Counter((r["season_end"], r["season_type"]) for r in rows)
        expected = {}
        for label, count in (src["refs"].get(f"espn{pid}") or {}).items():
            y, kind = label.split("-", 1)
            expected[int(y), {REG: "REGULAR", PLAY: "PLAYOFFS"}[kind]] = count
        mismatch = []
        partial = []
        for y, kind in sorted(observed.keys() | expected.keys()):
            actual = observed[y, kind]
            target = expected.get((y, kind))
            if target is None:
                partial.append([y, kind])
            elif actual != target:
                mismatch.append([y, kind, actual, target])
            reference = (
                f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/stats?seasontype={2 if kind=='REGULAR' else 3}"
                if target is not None
                else None
            )
            db.execute(
                "INSERT OR REPLACE INTO season_coverage VALUES (?,?,?,?,?,?,?,?)",
                (
                    pid,
                    y,
                    kind,
                    cutoff,
                    actual,
                    target,
                    reference,
                    "COUNT_RECONCILED" if actual == target else "PARTIAL",
                ),
            )
        issues = db.execute(
            "SELECT COUNT(*) FROM dd_issue WHERE athlete=?", (pid,)
        ).fetchone()[0]
        ok, bad = (
            verify_nba(db, pid, official, rows, teams, cutoff)
            if c["identity_status"] == "VERIFIED"
            else (0, 0)
        )
        start = c["first_year"]
        proof = db.execute(
            "SELECT * FROM archive_check WHERE pid=? AND cutoff<=? ORDER BY cutoff DESC LIMIT 1",
            (pid, cutoff),
        ).fetchone()
        debut = None
        if (
            proof
            and rows
            and c["identity_status"] == "VERIFIED"
            and proof["debut"] == rows[0]["game_date"]
            and c["birth_date"]
            and c["birth_date"] < proof["debut"]
            and start
            and start <= rows[0]["season_end"]
        ):
            debut = proof["debut"]
        status = "PENDING"
        if mismatch or bad or issues or c["identity_status"] == "IDENTITY_CONFLICT":
            status = "DISCREPANCY"
        elif rows:
            status = "PARTIAL"
            if (
                not partial
                and expected
                and start
                and start == rows[0]["season_end"]
                and c["identity_status"] == "VERIFIED"
            ):
                status = "COUNT_RECONCILED"
                if (
                    ok == len(rows)
                    and (
                        not proof
                        or (
                            debut
                            and proof["archive_count"] == len(rows)
                            and proof["cutoff"] == cutoff
                        )
                    )
                    and start >= 2004
                    and c["birth_date"] < rows[0]["game_date"]
                ):
                    status = "CERTIFIED"
                    if not proof:
                        # Ficha NBA que abarca explícitamente todas las apariciones.
                        debut = (
                            min(
                                datetime.strptime(g[0], "%b %d, %Y").date().isoformat()
                                for g in official["games"]
                                if g[3].startswith(("002", "004"))
                            )
                            if official.get("games")
                            else None
                        )
        audit = dict(
            mismatch=mismatch,
            partial=partial,
            issues=issues,
            nba_agree=ok,
            nba_conflict=bad,
            debut_game=proof["debut_game"] if proof and debut else None,
            archive_cutoff=proof["cutoff"] if proof else None,
            changes=json.loads(proof["details"]) if proof else [],
            first_observed=rows[0]["game_date"] if rows else None,
        )
        db.execute(
            "INSERT OR REPLACE INTO dd_snapshot VALUES (?,?,?,?,?,?,?)",
            (
                snapshot,
                cutoff,
                key,
                json.dumps(c, ensure_ascii=False),
                status,
                debut,
                json.dumps(audit),
            ),
        )
    db.commit()


def backfill(db, cutoff):
    from data.history_index import parse_index, store_index, hydrate_pending_events
    from engine.daily import BASE, LOG, get
    from engine.outlook import CUP, ERRORS

    pending = db.execute(
        """SELECT DISTINCT espn_player_id,season_end FROM season_coverage
           WHERE cutoff=? AND observed_games<expected_games""",
        (cutoff,),
    ).fetchall()
    failures = []
    teams = set(dict(db.execute("SELECT id,code FROM dd_team")))
    for pid, y in pending:
        try:
            payload = get(f"{LOG}/{pid}/gamelog?season={y}")
            games, skipped = parse_index(payload, y, cutoff)
            games = [
                g
                for g in games
                if g["game_date"] not in CUP and g["opponent_id"] in teams
            ]
            store_index(db, pid, y, cutoff, games, skipped)
        except ERRORS as exc:
            failures.append([pid, y, str(exc)[:120]])

    def fetch(endpoint, params):
        from data.history_batch import event_context

        summary = get(f"{BASE}/{endpoint}?event={params['event']}")
        ctx = event_context(summary["header"])
        if (
            not ctx
            or not set(ctx["sides"].values()) <= teams
            or ctx["game_date"] in CUP
        ):
            raise ValueError("Fuera del alcance NBA")
        return summary

    reports = hydrate_pending_events(db, None, cutoff, fetch, -1)
    with db:
        for report in reports:
            for conflict in report["conflicts"]:
                db.execute(
                    "INSERT OR IGNORE INTO dd_issue VALUES (?,?,?,?)",
                    (
                        conflict["espn_player_id"],
                        report["season_end"],
                        report["event_id"],
                        json.dumps(conflict),
                    ),
                )
    return dict(index_errors=failures, events=reports)


def sync(db, src, refresh=True, archive_dir=None):
    day = date.fromisoformat(src["day"])
    year = day.year + (day.month >= 10)
    if day > datetime.now(ET).date():
        raise ValueError("No se admite un corte futuro")
    candidates = inventory(db, src)
    ids = {p["espn_player_id"] for p in candidates if p["espn_player_id"]}
    for y in range(2004, year + 1):
        import_year(db, ids, y, day, year, refresh)
    review(db, src, candidates)
    repair = backfill(db, (day - timedelta(days=1)).isoformat())
    if archive_dir:
        from data.nba_archive import audit_files

        repair["archive_sha256"] = audit_files(
            db, (day - timedelta(days=1)).isoformat(), archive_dir
        )
    review(db, src, candidates)
    return repair


def export(db, src, folder):
    from engine.scenarios import historical_dd

    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    snapshot = src["day"]
    candidates = [
        historical_dd(db, r[0], snapshot)
        for r in db.execute(
            "SELECT candidate_key FROM dd_snapshot WHERE snapshot=? ORDER BY candidate_key",
            (snapshot,),
        )
    ]
    cutoff = candidates[0]["cutoff"]
    appearances = db.execute(
        """SELECT count(*),count(distinct event_id),sum(dd),
            count(distinct espn_player_id),min(game_date),max(game_date)
        FROM effective_player_games WHERE game_date<=? AND espn_player_id IN
        (SELECT espn_player_id FROM active_inventory WHERE snapshot_date=?)""",
        (cutoff, snapshot),
    ).fetchone()
    coverage = db.execute(
        """SELECT count(*),sum(status='COUNT_RECONCILED'),
        sum(expected_games is not null AND observed_games!=expected_games),
        sum(expected_games is null) FROM season_coverage WHERE cutoff=? AND espn_player_id IN
        (SELECT espn_player_id FROM active_inventory WHERE snapshot_date=?)""",
        (cutoff, snapshot),
    ).fetchone()
    annual = db.execute(
        """SELECT count(*),sum(ok) FROM (
        SELECT espn_player_id,season_end,min(status='COUNT_RECONCILED') AS ok
        FROM season_coverage WHERE cutoff=? AND espn_player_id IN (
        SELECT espn_player_id FROM active_inventory WHERE snapshot_date=?)
        GROUP BY espn_player_id,season_end)""",
        (cutoff, snapshot),
    ).fetchone()
    active = db.execute(
        """SELECT count(distinct espn_player_id),count(*),sum(dd) FROM effective_player_games
        WHERE game_date<=? AND espn_player_id IN (SELECT espn_player_id FROM active_inventory
        WHERE snapshot_date=? AND nba_player_id IS NOT NULL)""",
        (cutoff, snapshot),
    ).fetchone()
    data = dict(
        snapshot=snapshot,
        nba_subset=dict(
            histories=active[0],
            appearances=active[1],
            dd=active[2],
            careers=Counter(c["coverage"] for c in candidates if c["nba_player_id"]),
        ),
        player_years=annual[0],
        player_years_all_observed_phases_reconciled=annual[1],
        cutoff=cutoff,
        nba_active=len(src["nba"]) if "nba_directory" not in src["errors"] else None,
        directory=src.get("directory","NBA.com"),
        source_errors=src["errors"],
        espn_teams=len(src["rosters"]),
        upcoming_teams=len(src["upcoming"]),
        espn_roster=sum(len(r["athletes"]) for r in src["rosters"].values()),
        candidates=len(candidates),
        identified=sum(
            bool(c["nba_player_id"] and c["espn_player_id"]) for c in candidates
        ),
        identity=Counter(c["identity_status"] for c in candidates),
        histories=appearances[3],
        appearances=appearances[0],
        events=appearances[1],
        dd=appearances[2],
        non_dd=appearances[0] - appearances[2] if appearances[2] is not None else None,
        first=appearances[4],
        last=appearances[5],
        seasons=dict(
            player_phase=coverage[0],
            reconciled=coverage[1],
            discrepancies=coverage[2],
            missing=coverage[3],
        ),
        careers=Counter(c["coverage"] for c in candidates),
        nba_matches=sum(c["audit"]["nba_agree"] for c in candidates),
        nba_conflicts=sum(c["audit"]["nba_conflict"] for c in candidates),
        scheduled=sum(bool(c["next_game"]) for c in candidates),
        birth_dates=sum(bool(c["birth_date"]) for c in candidates),
        verified_debuts=sum(bool(c["debut_date"]) for c in candidates),
        unavailable=list(src["errors"]),
    )
    for name, value in [("cobertura", data), ("jugadores", candidates)]:
        (folder / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2)
        )
    return data


def main():
    import argparse
    from data.history_sources import capture

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path(".career/history.sqlite"))
    parser.add_argument("--out", type=Path, default=Path("informes"))
    parser.add_argument(
        "--archive-dir",
        type=Path,
        help="Directorio de Games.csv y PlayerStatistics.csv",
    )
    args = parser.parse_args()
    args.db.parent.mkdir(exist_ok=True, parents=True)
    db = connect_history(args.db)
    try:
        src = capture(datetime.now(ET).date(),db)
        repair = sync(db, src, archive_dir=args.archive_dir)
        summary=export(db,src,args.out)
        print({k:v for k,v in summary.items() if k not in ("source_errors","unavailable")})
        (args.out / "reparacion.json").write_text(
            json.dumps(repair, ensure_ascii=False)
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
