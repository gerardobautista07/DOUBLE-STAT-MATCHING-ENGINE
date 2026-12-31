"""Decode one game context using reconciled projections only."""

from datetime import date
from engine.symbolic_catalog import build_catalog
from engine.milestone_radar import scan_milestones
from engine.temporal_matching import temporal_matches
from engine.convergence import group_convergences, expression_chains, ranked_links
from engine.gematria import calculate_gematria


def decode_game(
    *,
    player_id,
    game_date,
    context,
    projections,
    birth_date=None,
    verified_debut_date=None,
    extra=None
):
    """Caller supplies verified identity, dates and same-game projections."""
    date.fromisoformat(game_date)
    if not player_id:
        raise ValueError("Player identity required.")
    catalog = build_catalog(**context)
    catalog.update(extra or {})
    milestones = []
    temporal = temporal_matches(
        game_date,
        birth_date=birth_date,
        debut_date=verified_debut_date,
        expressions=catalog,
    )
    pending = []
    for projection in projections:
        if projection.get("coverage_status") != "COUNT_RECONCILED":
            pending.append(
                {
                    "scope": projection.get("scope"),
                    "status": projection.get("coverage_status"),
                    "reason": projection.get("reason"),
                }
            )
            continue
        if not projection["applies"]:
            continue
        milestones.extend(scan_milestones(projection, catalog))
        last_dd = projection.get("last_dd_date")
        if last_dd:
            for row in temporal_matches(
                game_date, last_dd_date=last_dd, expressions=catalog
            ):
                if row["temporal_role"] == "since_last_dd":
                    item = {**row, "scope": projection["scope"]}
                    if item not in temporal:
                        temporal.append(item)
    milestones.sort(
        key=lambda m: (
            m["operation"] != "EXACT_EQUALITY",
            m["expression_role"] != "double_double",
            m["value"],
        )
    )
    return {
        "catalog": {
            k: {"phrase": v, "ciphers": calculate_gematria(v)}
            for k, v in catalog.items()
        },
        "ranked_links": ranked_links(milestones, temporal),
        "player_id": player_id,
        "game_date": game_date,
        "context": dict(context),
        "pending_scopes": pending,
        "milestone_evidence": milestones,
        "temporal_evidence": temporal,
        "shared_value_convergences": group_convergences(milestones, temporal),
        "expression_chains": expression_chains(milestones, temporal),
        "interpretation": "NUMEROLOGICAL_EVIDENCE_NOT_PROBABILITY",
    }
