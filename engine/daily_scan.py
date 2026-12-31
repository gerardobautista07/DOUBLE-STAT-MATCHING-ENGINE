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
    from engine.scenarios import historical_dd

    keys = db.execute(
        """SELECT candidate_key FROM dd_snapshot WHERE snapshot=?
        ORDER BY status='CERTIFIED' DESC, candidate_key""",
        (snapshot,),
    ).fetchall()
    if not keys:
        raise ValueError("Captura vacía")
    players = []
    for (key,) in keys:
        player = historical_dd(db, key, snapshot)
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
                    if player.get("next_game")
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
        report = scan_sqlite(
            db, db.execute("SELECT max(snapshot) FROM dd_snapshot").fetchone()[0]
        )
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
