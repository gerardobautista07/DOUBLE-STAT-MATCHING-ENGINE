"""Coverage dashboard for every active candidate; no predictions or career totals."""
import argparse
from collections import Counter
import json
from pathlib import Path

from data.history_store import connect_history, iso_date
from data.history_profiles import init_profiles
from data.profile_dates import verified_debuts
from data.history_queries import query_dd, HistoryCoverageError


def build_readiness(db, cutoff, current_season):
    cutoff=iso_date(cutoff)
    snapshot=db.execute("SELECT MAX(snapshot_date) FROM active_inventory").fetchone()[0]
    if not snapshot:
        raise ValueError("Missing active inventory.")
    inventory=db.execute("SELECT * FROM active_inventory WHERE snapshot_date=? ORDER BY candidate_key",(snapshot,)).fetchall()
    debuts=verified_debuts(db)
    players=[]
    for player in inventory:
        aid=player["espn_player_id"]
        options=[r[0] for r in db.execute("""SELECT season_end FROM career_season_options
            WHERE espn_player_id=? AND cutoff=? ORDER BY season_end""",(aid,cutoff))]
        audits={r["season_end"]:r["status"] for r in db.execute("""SELECT season_end,status FROM gamelog_index_audit
            WHERE espn_player_id=? AND cutoff=?""",(aid,cutoff))}
        observations=db.execute("""SELECT COUNT(*) FROM player_games
            WHERE espn_player_id=? AND game_date<=?""",(aid,cutoff)).fetchone()[0]
        index_count=db.execute("""SELECT COUNT(*) FROM gamelog_index
            WHERE espn_player_id=? AND cutoff=?""",(aid,cutoff)).fetchone()[0]
        certificates=[]
        for row in db.execute("""SELECT season_end,season_type FROM season_coverage
            WHERE espn_player_id=? AND cutoff=? AND status='COUNT_RECONCILED'""",(aid,cutoff)):
            try:
                query_dd(db,aid,[row["season_end"]],[row["season_type"]],cutoff)
                certificates.append({"season_end":row["season_end"],"competition":row["season_type"]})
            except HistoryCoverageError:
                continue
        status="NO_ESPN_ID" if not aid else (
            "CURRENT_REGULAR_RECONCILED" if any(c["season_end"]==current_season and c["competition"]=="REGULAR" for c in certificates)
            else "PENDING_COVERAGE")
        players.append({"candidate_key":player["candidate_key"],"name":player["full_name"],
            "espn_player_id":aid,"nba_player_id":player["nba_player_id"],
            "identity_status":player["identity_status"],"status":status,"career_complete":False,
            "verified_debut":debuts.get(aid),"candidate_seasons":options,
            "index_status_by_season":audits,"observed_rows":observations,
            "indexed_rows":index_count,"reconciled_scopes":certificates})
    return {"scope":"COVERAGE_ONLY_NOT_PREDICTION","cutoff":cutoff,"snapshot":snapshot,
         "current_season":current_season,"inventory":len(players),"status_counts":dict(Counter(r["status"] for r in players)),
         "players_with_observations":sum(r["observed_rows"]>0 for r in players),
         "players_with_index":sum(r["indexed_rows"]>0 for r in players),
         "players_with_reconciled_scope":sum(bool(r["reconciled_scopes"]) for r in players),
         "players_with_verified_debut":sum(bool(r["verified_debut"]) for r in players),
         "career_certified":0,"integrity":db.execute("PRAGMA integrity_check").fetchone()[0],"players":players}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--cutoff",required=True)
    parser.add_argument("--season",type=int,required=True)
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    db=connect_history(args.db)
    try:
        init_profiles(db)
        report=build_readiness(db,args.cutoff,args.season)
        args.report.write_text(json.dumps(report,indent=2,ensure_ascii=False))
        print("SCENARIO READINESS:",json.dumps({k:v for k,v in report.items() if k!="players"}),flush=True)
        return int(report["integrity"]!="ok")
    finally:
        db.close()


if __name__=="__main__":
    raise SystemExit(main())
