"""Decode one game context using reconciled projections only."""

from datetime import date
from engine.symbolic_catalog import build_catalog
from engine.milestone_radar import scan_milestones
from engine.temporal_matching import temporal_matches
from engine.convergence import (
    numerical_bridges,
    group_convergences,
    expression_chains,
    ranked_links,
)
from engine.gematria import calculate_gematria
from engine.dates import (
    birthday_context,
    date_numerology,
    calendar_interval,
    last_anniversary,
    next_anniversary,
)


def decode_game(
    *,
    player_id,
    game_date,
    context,
    projections,
    birth_date=None,
    verified_debut_date=None,
    cutoff=None,
    contextual_dates=None,
    provenance=None,
    sports_projections=(),
    extra=None
):
    """Caller supplies verified identity, dates and same-game projections."""
    date.fromisoformat(game_date)
    if not player_id:
        raise ValueError("Player identity required.")
    day = date.fromisoformat(game_date)
    catalog = build_catalog(
        **{
            **context,
            "weekday": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()[
                day.weekday()
            ],
            "month": "January February March April May June July August September October November December".split()[
                day.month - 1
            ],
        }
    )
    catalog.update(extra or {})
    if cutoff and date.fromisoformat(cutoff) >= day:
        raise ValueError("Corte posterior al partido")
    if any(
        d >= game_date or (cutoff and d > cutoff)
        for d in (contextual_dates or {}).values()
    ):
        raise ValueError("Evento contextual posterior al corte")
    milestones = []
    temporal = temporal_matches(
        game_date,
        birth_date=birth_date,
        debut_date=verified_debut_date,
        expressions=catalog,
        contextual_dates=contextual_dates,
    )
    pending = []
    alerts = []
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
        if projection["current"]["games"] == 665 and projection["scope"] not in alerts:
            alerts.append(projection["scope"])
        milestones.extend(scan_milestones(projection, catalog))
        last_dd = projection.get("last_dd_date")
        last_game = projection.get("last_game_date")
        if any(
            d and (d >= game_date or (cutoff and d > cutoff))
            for d in (last_dd, last_game)
        ):
            raise ValueError("Historical event must precede target")
        if last_dd or last_game:
            for row in temporal_matches(
                game_date,
                last_dd_date=last_dd,
                last_game_date=last_game,
                expressions=catalog,
            ):
                if row["temporal_role"] in ("since_last_dd", "since_last_game"):
                    item = {**row, "scope": projection["scope"]}
                    if item not in temporal:
                        temporal.append(item)
    for row in temporal:
        row.update(
            cutoff=cutoff,
            source=(
                row["scope"].get("source", "projection")
                if isinstance(row.get("scope"), dict)
                else "calendar/context"
            ),
            condition="SCHEDULED_DATE",
        )
    for row in milestones:
        scope = row["scope"] if isinstance(row["scope"], dict) else {}
        row.update(
            cutoff=scope.get("cutoff", cutoff), source=scope.get("source", "projection")
        )
    milestones.sort(
        key=lambda m: (
            m["operation"] != "EXACT_EQUALITY",
            m["expression_role"] != "double_double",
            m["value"],
        )
    )
    # Keep the alternative DD definition outside all historical grade calculations.
    sports_matches = [
        item
        for projection in sports_projections
        if projection.get("coverage_status") == "COUNT_RECONCILED"
        and projection["applies"]
        for item in scan_milestones(projection, catalog)
        if item["counter"] == "dd"
    ]
    calendar = {
        "game": date_numerology(game_date),
        "birthday": birthday_context(birth_date, game_date) if birth_date else None,
        "debut": None,
    }
    if verified_debut_date:
        debut = date.fromisoformat(verified_debut_date)
        calendar["debut"] = dict(
            date=verified_debut_date,
            elapsed=calendar_interval(debut, day),
            previous=str(last_anniversary(debut, day)),
            upcoming=str(next_anniversary(debut, day)),
        )
    return {
        "calendar": calendar,
        "sports_dd_milestones": sports_matches,
        "catalog_sources": provenance or {},
        "catalog": {
            k: {"phrase": v, "ciphers": calculate_gematria(v)}
            for k, v in catalog.items()
        },
        "numerical_bridges": numerical_bridges(milestones, temporal),
        "alerts_666": alerts,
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
