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

    from nba_api.stats.static import players as nba_players
    identities={str(p["id"]):p for p in nba_players.get_players()}

    def load(player):
        games = [g for g in schedule.get(player["espn_team_id"], [])
                 if g["game_date"] >= reference]
        if not games:
            return None
        games = [g for g in games if g["game_date"] == games[0]["game_date"]]
        if len(games) != 1:
            raise ValueError("Ambiguous daily schedule.")
        game = games[0]
        profile = profiles[player["candidate_key"]]
        aid = player["espn_player_id"]
        player["next_game"] = game
        projections = (build_projections(db, aid, game, years) if aid and game["game_date"] == reference else
                       [{"scope": "history", "coverage_status": "IDENTITY_PENDING" if not aid else "FUTURE_CUTOFF_PENDING"}])
        context={"player":player["full_name"],"team":game["team"],
                 "opponent":game["opponent"],"arena":game["arena"]}
        for role in ("team","opponent"):
            for suffix in ("city","short","abbreviation"):
                key=role+"_"+suffix
                if game.get(key):
                    context[key]=game[key]
        identity=identities.get(str(player.get("nba_player_id")))
        if identity and identity["full_name"]==player["full_name"]:
            for key in ("first_name","last_name"):
                if identity.get(key):
                    context[key]=identity[key]
        return {"game_date": game["game_date"],
                "context": context,
                "projections": projections,
                "birth_date": profile.get("birthday", {}).get("birth_date"),
                "verified_debut_date": profile.get("debut", {}).get("date")}

    result = scan_active_roster(roster, load)
    result.update(reference=reference, inventory_snapshot=snapshot,
                  scope="NEXT_SCHEDULED_GAME_WITHIN_WINDOW", history_seasons=list(years))
    return result


def main():
    import argparse
    import json
    from pathlib import Path
    import requests
    from data.history_store import connect_history
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--first-season", type=int, default=2004)
    args = parser.parse_args()
    day = date.fromisoformat(args.reference)
    if not args.db.is_file():
        parser.error("Existing history database required.")
    events = {}
    sources = []
    for offset in range(8):
        query_day = day + timedelta(days=offset)
        response = requests.get(
            "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
            params={"dates": query_day.strftime("%Y%m%d"), "limit": 100}, timeout=30)
        response.raise_for_status()
        sources.append(response.url)
        for event in response.json()["events"]:
            events[str(event["id"])] = event
    scoreboard = {"events": list(events.values())}
    season = day.year + int(day.month >= 10)
    db = connect_history(args.db)
    try:
        report = run_daily_scan(db, scoreboard, args.reference,
                                range(args.first_season, season + 1))
        report["schedule_sources"] = sources
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2),
                               encoding="utf-8")
        print("DAILY SCAN:", json.dumps({k: v for k, v in report.items()
                                       if k != "players"}))
    finally:
        db.close()


if __name__ == "__main__":
    main()
