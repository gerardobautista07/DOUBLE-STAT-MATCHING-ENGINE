"""Adaptador del piloto. Las ventanas y el corte proceden del único resumen SQLite."""

from engine.scenarios import surname
from engine.symbolic_catalog import SYMBOLIC_REFERENCES
from data.nba_teams import NBA_TEAMS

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
    for label, r in (record["observed"] or {}).items():
        if not r or "next_dd" not in r:
            continue
        current = {"games": r["games"], "dd": r["dd"]}
        projections.append(
            dict(
                scope={"label": label, "cutoff": record["cutoff"]},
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
            first_name=player.split()[0],
            last_name=surname(player),
            team=team["name"],
            opponent=rival["name"],
            arena=game.get("arena"),
            team_short=record["team"],
            opponent_short=record["opponent"],
        ),
        projections=build_projections(record),
        birth_date=(
            record["birth_date"] if record["identity_status"] == "VERIFIED" else None
        ),
        verified_debut_date=record["debut_date"],
        extra=extra,
    )
