"""Roster-wide orchestration; adapters supply verified game and history data."""

from engine.decoder import decode_game


def scan_active_roster(players, load_context):
    """Emit one result per active player, including unavailable data."""
    roster = list(players)
    ids = [str(p["player_id"]) for p in roster]
    if len(set(ids)) != len(ids) or any(not x for x in ids):
        raise ValueError("Roster identities must be unique and nonempty.")
    results = []
    for player, player_id in zip(roster, ids):
        row = {"player_id": player_id, "player": dict(player)}
        try:
            payload = load_context(player)
            if payload is None:
                row["status"] = "NEXT_GAME_UNVERIFIED"
            else:
                decoded = decode_game(player_id=player_id, **payload)
                row["analysis"] = decoded
                if decoded["pending_scopes"] or not payload["projections"]:
                    row["status"] = "HISTORY_PENDING"
                elif any(link["primary"] for link in decoded["ranked_links"]):
                    row["status"] = "CONVERGENCES"
                elif decoded["milestone_evidence"] or decoded["temporal_evidence"]:
                    row["status"] = "MATCHES"
                else:
                    row["status"] = "NO_MATCH"
        except Exception as exc:
            row["status"] = "ANALYSIS_ERROR"
            row["error"] = type(exc).__name__ + ": " + str(exc)
        results.append(row)
    counts = {}
    for row in results:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return {
        "roster_count": len(roster),
        "reported_count": len(results),
        "status_counts": counts,
        "players": results,
    }


def scan_sqlite(db, snapshot):
    from data.decoder_adapter import payload

    players = []
    for player in roster(db, snapshot):
        key = player["player_id"]
        player.update(
            player_id=key,
            sources={
                "history": "https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_nba_player_boxscores",
                "espn": (
                    f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{player['espn_player_id']}/stats"
                    if player["espn_player_id"]
                    else None
                ),
                "nba": (
                    f"https://www.nba.com/player/{player['nba_player_id']}"
                    if player["nba_player_id"]
                    else None
                ),
                "debut": (
                    f"https://www.nba.com/game/{player['audit']['debut_game']}/box-score"
                    if player["audit"].get("debut_game")
                    else None
                ),
                "game": (
                    f"https://www.espn.com/nba/game/_/gameId/{player['next_game']['game_id']}"
                    if (player.get("next_game") or {}).get("game_id")
                    else None
                ),
            },
        )
        players.append(player)
    report = scan_active_roster(players, payload)
    report["players"].sort(
        key=lambda r: (
            r["status"] != "CONVERGENCES",
            -max(
                (
                    len(g["direct"])
                    for g in r.get("analysis", {}).get("ranked_links", [])
                    if g["primary"]
                ),
                default=0,
            ),
            r["player"]["full_name"],
        )
    )
    report["snapshot"] = snapshot
    report["interpretation"] = "Evidencia descriptiva. Ninguna probabilidad predictiva."
    return report


def roster(db, snapshot):
    """Union of active inventory and snapshots. Missing or invalid contexts stay visible."""
    import json
    from datetime import date, timedelta
    from engine.scenarios import historical_dd

    inventory = {
        r["candidate_key"]: dict(r)
        for r in db.execute(
            "SELECT * FROM active_inventory WHERE snapshot_date=?", (snapshot,)
        )
    }
    records = {
        key: (cutoff, context)
        for key, cutoff, context in db.execute(
            "SELECT candidate_key,cutoff,context FROM dd_snapshot WHERE snapshot=?",
            (snapshot,),
        )
    }
    if not inventory and not records:
        raise ValueError("Captura vacía")
    if len({v[0] for v in records.values()}) > 1:
        raise ValueError("Cortes incompatibles")
    cutoff = next(
        (v[0] for v in records.values()),
        str(date.fromisoformat(snapshot) - timedelta(days=1)),
    )
    for key in sorted(inventory.keys() | records.keys()):
        base = inventory.get(key, {})
        try:
            if key not in records:
                raise ValueError("MISSING_SNAPSHOT")
            player = historical_dd(db, key, snapshot)
            if base and any(
                player.get(f) != base[f] for f in ("nba_player_id", "espn_player_id")
            ):
                raise ValueError("SNAPSHOT_IDENTITY_CONFLICT")
        except (ValueError, KeyError, RuntimeError, TypeError, IndexError) as exc:
            raw = records.get(key, (None, "{}"))[1]
            try:
                context = json.loads(raw)
            except (ValueError, TypeError):
                context = {}
            if (
                not isinstance(context, dict)
                or str(exc) == "SNAPSHOT_IDENTITY_CONFLICT"
            ):
                context = {}
            player = dict(
                nba_player_id=None, espn_player_id=None, full_name=key, next_game=None
            )
            player.update(context)
            player.update(base)
            if not isinstance(player.get("next_game"), dict):
                player["next_game"] = None
            player.update(
                audit={},
                coverage="PENDING",
                cutoff=cutoff,
                observed=None,
                sports_observed=None,
                debut_date=None,
                history_error=str(exc),
            )
        player["player_id"] = key
        yield player


def latest_snapshot(db):
    return db.execute(
        """SELECT max(day) FROM (
        SELECT max(snapshot_date) day FROM active_inventory UNION ALL SELECT max(snapshot) FROM dd_snapshot)"""
    ).fetchone()[0]


if __name__ == "__main__":
    import argparse, gzip, json
    from pathlib import Path
    from data.history_store import connect_history

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=".career/history.sqlite")
    parser.add_argument("--out", type=Path, default=Path("informes"))
    args = parser.parse_args()
    db = connect_history(args.db)
    try:
        report = scan_sqlite(db, latest_snapshot(db))
    finally:
        db.close()
    args.out.mkdir(exist_ok=True, parents=True)
    with gzip.open(
        args.out / "analisis.json.gz", "wt", encoding="utf8", compresslevel=4
    ) as stream:
        json.dump(report, stream, ensure_ascii=False, separators=(",", ":"))
    print(report["status_counts"])
    if report["status_counts"].get("ANALYSIS_ERROR"):
        raise SystemExit("Error de análisis. Revisar expedientes.")
