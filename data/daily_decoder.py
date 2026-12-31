"""Daily DD scan from persisted inventory and an ESPN scoreboard response."""
from datetime import date, timedelta
from data.game_schedule import scheduled_contexts
from data.decoder_adapter import build_projections
from data.profile_dates import build_date_report
from engine.daily_scan import scan_active_roster


def run_daily_scan(db, scoreboard, reference, history_seasons):
    day = date.fromisoformat(reference)
    dates = build_date_report(db, reference)
    snapshot = dates["inventory_snapshot"]
    roster = [dict(row) for row in db.execute(
        "SELECT * FROM active_inventory WHERE snapshot_date=? ORDER BY candidate_key",
        (snapshot,))]
    for player in roster:
        player["player_id"] = player["candidate_key"]
    profiles = {row["candidate_key"]: row for row in dates["players"]}
    schedule = scheduled_contexts(scoreboard)
    years = tuple(history_seasons)

    def load(player):
        games = [g for g in schedule.get(player["espn_team_id"], [])
                 if g["game_date"] == reference]
        if not games:
            return None
        if len(games) != 1:
            raise ValueError("Ambiguous daily schedule.")
        game = games[0]
        profile = profiles[player["candidate_key"]]
        aid = player["espn_player_id"]
        projections = (build_projections(db, aid, game, years) if aid else
                       [{"scope": "history", "coverage_status": "IDENTITY_PENDING"}])
        return {"game_date": reference,
                "context": {"player": player["full_name"], "team": game["team"],
                            "opponent": game["opponent"], "arena": game["arena"]},
                "projections": projections,
                "birth_date": profile.get("birthday", {}).get("birth_date"),
                "verified_debut_date": profile.get("debut", {}).get("date")}

    result = scan_active_roster(roster, load)
    result.update(reference=reference, inventory_snapshot=snapshot,
                  scope="DAILY_SCHEDULE_ONLY", history_seasons=list(years))
    return result
