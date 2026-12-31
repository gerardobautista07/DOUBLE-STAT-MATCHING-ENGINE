"""Retrospective DD estimates conditional on playing. Never consume numerical scores."""

from datetime import date
from scipy.stats import beta
from sports_probability.baseline import Game, estimate_dd
from sports_probability.dd_pathways import joint_pathways


def inputs(db, cutoff):
    from data.sports_inputs import prepare
    from collections import defaultdict

    prepare(db)
    players = defaultdict(list)
    for row in db.execute(
        """SELECT espn_player_id,event_id,game_date,pts,reb,ast,dd,label_source
        FROM sports_dd WHERE game_date<=? ORDER BY game_date,event_id""",
        (date.fromisoformat(cutoff).isoformat(),),
    ):
        players[row[0]].append(tuple(row[1:]))
    return players


def forecast(player, history, model=None):
    game = player.get("next_game")
    out = dict(
        probability=None,
        conditional_on_playing=True,
        participation_probability=None,
        point_in_time_verified=False,
        interval_95=None,
        pathways=None,
    )
    if not game:
        return dict(out, status="NO_FIXTURE")
    day = date.fromisoformat(game["game_date"])
    cutoff = date.fromisoformat(player["cutoff"])
    if day <= cutoff:
        raise ValueError("Target must follow cutoff")
    if player.get("identity_status") != "VERIFIED" or player["coverage"] not in (
        "CERTIFIED",
        "COUNT_RECONCILED",
    ):
        return dict(out, status="UNVERIFIED_HISTORY")
    rows = sorted(
        (r for r in history if date.fromisoformat(r[1]) <= cutoff), key=lambda r: r[1]
    )
    observed = (player.get("observed") or {}).get("total / carrera")
    if (
        not observed
        or len(rows) != observed["games"]
        or any(None in r[2:6] for r in rows)
    ):
        return dict(out, status="INCOMPLETE_INPUTS")
    games = [Game(r[0], date.fromisoformat(r[1]), r[5]) for r in rows]
    base = estimate_dd(games, target_date=day, history_complete=True)
    scoped = (player.get("sports_observed") or {}).get("total / carrera")
    if scoped and (scoped["games"], scoped["dd"]) != (base["games"], base["dd"]):
        return dict(out, status="COUNTER_CONFLICT")
    routes = joint_pathways(r[2:5] for r in rows)
    out.update(
        base,
        sources=sorted({r[6] for r in rows}),
        pathways={
            k: routes[k]
            for k in (
                "pts_reb",
                "pts_ast",
                "reb_ast",
                "all_three",
                "dd",
                "games",
                "status",
            )
            if k in routes
        },
    )
    if base["probability"] is not None:
        k, n = base["dd"], base["games"]
        out["interval_95"] = beta.ppf([0.025, 0.975], k + 1, n - k + 1).tolist()
        out["interval_scope"] = "BASELINE_BETA_POSTERIOR"
        out["baseline_probability"] = base["probability"]
        if model:
            out.update(model(rows, game, cutoff))
    return out
