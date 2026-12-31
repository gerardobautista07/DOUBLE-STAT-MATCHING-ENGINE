"""Explicit historical scope adapter; never infer career completeness."""
from datetime import date, timedelta
from engine.scenarios import evaluate_scope, WEEKDAYS, validate_context


def build_projections(db, espn_player_id, game_context, history_seasons):
    day = date.fromisoformat(game_context["game_date"])
    cutoff = (day - timedelta(days=1)).isoformat()
    validate_context(game_context, cutoff)
    season = game_context["season_end"]
    competition = game_context["season_type"]
    seasons = sorted(set(history_seasons))
    if season not in seasons or any(s > season for s in seasons):
        raise ValueError("History window must include current season and no future seasons.")
    scopes = [
        ("season", [season], [competition], {}),
        ("history_window", seasons, [competition], {}),
        ("history_home", seasons, [competition], {"location": "HOME"}),
        ("history_away", seasons, [competition], {"location": "AWAY"}),
        ("history_opponent", seasons, [competition], {"opponent_id": game_context["opponent_id"]}),
        ("history_team", seasons, [competition], {"team_id": game_context["team_id"]}),
        ("history_weekday", seasons, [competition], {"weekday": WEEKDAYS[day.weekday()]}),
        ("history_month", seasons, [competition], {"month": day.month}),
        ("history_playoffs", seasons, ["PLAYOFFS"], {}),
        ("history_regular_and_playoffs", seasons, ["REGULAR", "PLAYOFFS"], {}),
    ]
    projections = []
    for label, years, types, filters in scopes:
        result = evaluate_scope(db, espn_player_id, game_context, cutoff,
                                years, types, **filters)
        if result["projection"] is None:
            projections.append({"scope": {"label": label, "seasons": years,
                                "season_types": types, **filters},
                                "coverage_status": result["status"],
                                "reason": result.get("reason")})
        else:
            projection = result["projection"]
            projection["scope"]["label"] = label
            projections.append(projection)
    return projections
