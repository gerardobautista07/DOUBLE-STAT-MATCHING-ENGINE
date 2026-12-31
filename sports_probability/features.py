"""Experimental sports-only features for a reconciled season window."""
from datetime import date
from sports_probability.history_adapter import estimate_season


def _rate(rows):
    n = len(rows)
    k = sum(row[3] for row in rows)
    return {"games": n, "dd": k, "rate": k / n if n else None}


def season_features(db, *, espn_player_id, season_end, season_type,
                    target_date, opponent_id, location):
    if location not in ("HOME", "AWAY") or not opponent_id:
        raise ValueError("Invalid upcoming matchup")
    baseline = estimate_season(
        db, espn_player_id=espn_player_id, season_end=season_end,
        season_type=season_type, target_date=target_date)
    result = {"baseline": baseline, "features": None,
              "opponent_id": str(opponent_id), "location": location}
    if baseline["probability"] is None:
        return result
    rows = db.execute(
        """SELECT event_id, location, opponent_id, dd
           FROM effective_player_games
           WHERE espn_player_id=? AND season_end=? AND season_type=?
           AND game_date<? ORDER BY game_date DESC,event_id DESC""",
        (str(espn_player_id), season_end, season_type,
         target_date.isoformat())).fetchall()
    if len(rows) != baseline["games"] or sum(r[3] for r in rows) != baseline["dd"]:
        raise ValueError("History changed during feature extraction")
    features = {"season": _rate(rows)}
    for n in (5, 10, 20):
        features[f"last_{n}"] = _rate(rows[:n])
    for side in ("HOME", "AWAY"):
        features[side.lower()] = _rate([r for r in rows if r[1] == side])
    features["opponent"] = _rate([r for r in rows if r[2] == str(opponent_id)])
    features["matching_location"] = features[location.lower()].copy()
    result["features"] = features
    return result
