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
                elif decoded["expression_chains"] or decoded["shared_value_convergences"]:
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
    return {"roster_count": len(roster), "reported_count": len(results),
            "status_counts": counts, "players": results}
