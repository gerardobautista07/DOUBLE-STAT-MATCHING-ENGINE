"""Adaptador del piloto. Las ventanas y el corte proceden del único resumen SQLite."""

from engine.scenarios import surname, EAST
from engine.symbolic_catalog import SYMBOLIC_REFERENCES
from data.nba_teams import NBA_TEAMS, DIVISIONS

TEAMS = {t["abbreviation"]: t for t in NBA_TEAMS}


def build_projections(record):
    if record["coverage"] not in ("COUNT_RECONCILED", "CERTIFIED"):
        return [
            dict(
                scope={"label": "history_window"},
                coverage_status=record["coverage"],
                reason="Historial sin conciliar",
            )
        ]
    projections = []
    seen = {}
    queries = query_labels(record)
    for label, r in (record["observed"] or {}).items():
        if not r or "next_dd" not in r:
            continue
        key = r.get("equivalent_to", label)
        if key in seen:
            seen[key]["aliases"].append(label)
            continue
        seen[key] = dict(
            label=label,
            aliases=[],
            cutoff=record["cutoff"],
            source="effective_player_games",
        )
        current = {"games": r["games"], "dd": r["dd"]}
        projections.append(
            dict(
                scope=seen[key],
                last_game_date=r.get("last_game"),
                applies=True,
                coverage_status="COUNT_RECONCILED",
                current=current,
                last_dd_date=r["last_dd"],
                outcomes={
                    "DNP": current,
                    "PLAYS_NO_DD": dict(current, games=r["next_game"]),
                    "PLAYS_DD": dict(games=r["next_game"], dd=r["next_dd"]),
                },
            )
        )
    for scope in seen.values():
        scope["queries"] = [
            q
            for q, label in queries.items()
            if label in [scope["label"], *scope["aliases"]]
        ]
    return projections


def payload(record, phrases=()):
    game = record["next_game"]
    if not game:
        return None
    if game["game_date"] <= record["cutoff"] or record["team"] == record["opponent"]:
        raise ValueError("Corte o rival incompatible")
    player = record["full_name"]
    team = TEAMS[record["team"]]
    rival = TEAMS[record["opponent"]]
    extra = {
        "team_city": team["city"],
        "team_name": team["nickname"],
        "opponent_city": rival["city"],
        "opponent_name": rival["nickname"],
    }
    extra.update(
        {
            f"custom_{i}": v
            for i, v in enumerate(phrases)
            if v not in SYMBOLIC_REFERENCES.values()
        }
    )
    return dict(
        game_date=game["game_date"],
        context=dict(
            player=player,
            player_aliases=record.get("verified_aliases", ()),
            team_aliases=team["aliases"],
            opponent_aliases=rival["aliases"],
            team_division=DIVISIONS.get(record["team"]),
            opponent_division=DIVISIONS.get(record["opponent"]),
            team_conference=(
                "Eastern Conference" if record["team"] in EAST else "Western Conference"
            ),
            opponent_conference=(
                "Eastern Conference"
                if record["opponent"] in EAST
                else "Western Conference"
            ),
            first_name=player.split()[0],
            last_name=surname(player),
            team=team["name"],
            opponent=rival["name"],
            arena=game.get("arena"),
            team_short=record["team"],
            opponent_short=record["opponent"],
        ),
        projections=build_projections(record),
        cutoff=record["cutoff"],
        contextual_dates={role:record[k] for role,k in (
            ("since_team_join","verified_team_join"),("since_team_matchup","last_meeting"))
            if record.get(k)},
        birth_date=(
            record["birth_date"] if record["identity_status"] == "VERIFIED" else None
        ),
        verified_debut_date=record["debut_date"],
        extra=extra,
    )


def query_labels(record):
    """The pilot's 10 base and 3×8 contextual queries, mapped to shared counters."""
    from datetime import date
    from engine.scenarios import DAYS, REG, PLAY

    phase = record.get("season_type", REG)
    game = record.get("next_game") or {}
    day = date.fromisoformat(game["game_date"]) if game else None
    labels = {
        "season": phase + " / temporada",
        "history_window": phase + " / carrera",
        "history_home": phase + " / HOME",
        "history_away": phase + " / AWAY",
        "history_opponent_base": phase + " / rival",
        "history_team": phase + " / equipo",
        "history_weekday": phase + " / " + (DAYS[day.weekday()] if day else ""),
        "history_month": phase + " / mes",
        "history_playoffs": PLAY + " / carrera",
        "history_regular_and_playoffs": "total / carrera",
    }
    for prefix in ("season", "history", "combined"):
        scope = "total" if prefix == "combined" else phase
        for suffix, key in (
            ("venue_side", record.get("location", "")),
            ("opponent", "rival"),
            ("opponent_side", "rival y sede"),
            ("team_side", "equipo y sede"),
            ("team_opponent", "duelo de equipos"),
            ("weekday_side", "día y sede"),
            ("weekday_opponent", "día y rival"),
            ("month_side", "mes y sede"),
        ):
            if prefix == "season":
                key = "temporada y " + {
                    "venue_side": "sede",
                    "team_opponent": "duelo",
                }.get(suffix, key)
            labels[prefix + "_" + suffix] = scope + " / " + key
    return labels
