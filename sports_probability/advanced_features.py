"""Retrospective sports features; missing observations are never zeros."""
from datetime import date
from statistics import mean, pstdev
from sports_probability.features import season_features


def summarize(rows):
    result = {"games": len(rows), "sports_games": sum(r[2] is not None for r in rows)}
    for name, index in (("pts",2),("reb",3),("ast",4),("minutes",5),("starter",6)):
        values = [r[index] / 60 if name == "minutes" else r[index]
                  for r in rows if r[index] is not None]
        result[name] = {"observed":len(values),
                        "mean":mean(values) if values else None,
                        "std":pstdev(values) if len(values)>1 else None}
        if name in ("pts","reb","ast"):
            result[name]["rate_10"] = sum(v>=10 for v in values)/len(values) if values else None
    gaps = [max(0,10-sorted(r[2:5],reverse=True)[1]) for r in rows
            if all(v is not None for v in r[2:5])]
    result["dd_threshold_gap"] = {"observed":len(gaps),"mean":mean(gaps) if gaps else None}
    return result


def advanced_features(db, *, espn_player_id, season_end, season_type,
                      target_date, opponent_id, location):
    result = season_features(db,espn_player_id=espn_player_id,season_end=season_end,
                             season_type=season_type,target_date=target_date,
                             opponent_id=opponent_id,location=location)
    result["advanced"] = None
    if result["features"] is None:
        return result
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sports_game_stats'").fetchone()
    stats = "s.pts,s.reb,s.ast,s.minutes_seconds,s.starter" if exists else "NULL,NULL,NULL,NULL,NULL"
    join = "LEFT JOIN sports_game_stats s USING (espn_player_id,event_id)" if exists else ""
    rows = db.execute(f"""SELECT g.game_date,g.dd,{stats}
        FROM effective_player_games g {join}
        WHERE g.espn_player_id=? AND g.season_end=? AND g.season_type=?
        AND g.game_date<? ORDER BY g.game_date DESC,g.event_id DESC""",
        (str(espn_player_id),season_end,season_type,target_date.isoformat())).fetchall()
    if len(rows)!=result["baseline"]["games"]:
        raise ValueError("History changed during extraction")
    # Rest is relative to last observed game in this competition only.
    result["advanced"] = {"season":summarize(rows),
        **{f"last_{n}":summarize(rows[:n]) for n in (5,10,20)},
        "days_since_last_competition_game":(target_date-date.fromisoformat(rows[0][0])).days if rows else None,
        "point_in_time_verified":False}
    return result
