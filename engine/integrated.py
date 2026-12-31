"""One pass per roster. Keep separate estimates and link them by player and game."""

from data.decoder_adapter import payload
from engine.daily_scan import scan_active_roster, roster
from sports_probability.daily import inputs, forecast


def combine(player, history, model=None):
    row = scan_active_roster([player], payload)["players"][0]
    analysis = row.get("analysis", {})
    warnings = []
    try:
        sports = forecast(player, history, model)
    except (ValueError, KeyError, TypeError) as exc:
        sports = dict(probability=None, status="INPUT_ERROR", error=str(exc))
    if sports["probability"] is None:
        warnings.append(sports["status"])
    if row["status"] in ("HISTORY_PENDING", "ANALYSIS_ERROR", "NEXT_GAME_UNVERIFIED"):
        warnings.append(row.get("error", row["status"]))
    game = player.get("next_game") or {}
    availability = player.get("availability") or "UNKNOWN"
    if availability != "AVAILABLE":
        warnings.append(availability)
    if not game.get("arena"):
        warnings.append("ARENA_UNKNOWN")
    if not player.get("debut_date"):
        warnings.append("DEBUT_UNKNOWN")
    if not (player.get("observed") or {}).get("total / arena"):
        warnings.append("VENUE_HISTORY_PENDING")
    grade = next((r["grade"] for r in analysis.get("ranked_links", [])), None)
    # Cross references affect presentation only.
    sports["numerical_context"] = dict(
        grade=grade, alerts=analysis.get("alerts_666", [])
    )
    analysis["sports_context"] = dict(
        status=sports["status"], conditional_dd=sports["probability"]
    )
    row.update(
        analysis=analysis,
        sports=sports,
        grade=grade,
        availability=availability,
        warnings=warnings,
    )
    return row


def daily(db, snapshot, model=None, metadata=None):
    if metadata and metadata["snapshot"] != snapshot:
        raise ValueError("Metadata for a different roster")
    from data.sports_inputs import prepare

    prepare(db)
    histories = None
    for p in roster(db, snapshot):
        if histories is None:
            histories = inputs(db, p["cutoff"])
        if metadata:
            from data.catalog_enrichment import enrich

            enrich(p, metadata)
        row = combine(p, histories.get(p.get("espn_player_id"), []), model)
        if "history_error" in p:
            row["warnings"].append(p["history_error"])
        yield row
