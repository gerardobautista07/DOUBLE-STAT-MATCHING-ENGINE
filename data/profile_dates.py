"""Current-day calendar contexts from sourced public bios and documented debuts."""
import argparse
import json
from pathlib import Path
from data.history_store import connect_history, iso_date
from engine.dates import birthday_context, calendar_interval, date_numerology, date_analysis
from datetime import date

DEBUT_EVIDENCE = {
    "1966": ("2003-10-29", 2004, "https://www.nba.com/news/lebron-james-debut-games-career-lookback"),
    "4871145": ("2021-10-20", 2022, "https://cdn.nba.com/teams/uploads/sites/1610612760/2023/10/mediaguide-2324.pdf"),
}

def verified_debuts(db):
    result={}
    for aid,(day,year,reference) in DEBUT_EVIDENCE.items():
        rows=db.execute("""SELECT MIN(game_date) AS first_day, COUNT(*) AS games FROM player_games
            WHERE espn_player_id=? AND season_end=? AND season_type='REGULAR'""",(aid,year)).fetchone()
        if rows["first_day"]==day and rows["games"]>0:
            result[aid]={"date":day,"reference":reference,"status":"OFFICIAL_DATE_AND_OBSERVED_GAME"}
    return result

def build_date_report(db, reference):
    reference=iso_date(reference)
    snapshot=db.execute("SELECT MAX(snapshot_date) FROM active_inventory").fetchone()[0]
    inventory=[dict(r) for r in db.execute("SELECT * FROM active_inventory WHERE snapshot_date=?",(snapshot,))]
    # Do not present a newer roster as a historical as-of inventory.
    if not inventory or snapshot>reference:
        raise ValueError("Active inventory snapshot must not be later than report date.")
    bios={r["espn_player_id"]:dict(r) for r in db.execute("""
        SELECT p.* FROM player_profile_observation p
        WHERE p.snapshot_date=(SELECT MAX(q.snapshot_date) FROM player_profile_observation q
             WHERE q.espn_player_id=p.espn_player_id AND q.snapshot_date<=?)""",(reference,))}
    debuts=verified_debuts(db)
    out=[]
    for player in inventory:
        aid=player["espn_player_id"]
        bio=bios.get(aid)
        row={"candidate_key":player["candidate_key"],"player":player["full_name"],"espn_player_id":aid,
             "nba_player_id":player["nba_player_id"],"identity_status":player["identity_status"],
             "birthday_status":"PENDING","debut_status":"PENDING"}
        if bio and bio["name_status"]=="ESPN_NAME_MATCH" and bio["birth_date"] and bio["birth_date"]<=reference:
            row.update(birthday_status="ESPN_OBSERVED",birth_source=bio["source_url"],
                       birth_source_date=bio["snapshot_date"],
                       birthday=birthday_context(bio["birth_date"],reference))
        debut=debuts.get(aid)
        if debut and debut["date"]<=reference:
            row.update(debut_status=debut["status"],debut=debut,
                       since_debut=calendar_interval(date.fromisoformat(debut["date"]),date.fromisoformat(reference)))
            if "birthday" in row:
                row["calendar_analysis"]=date_analysis(row["birthday"]["birth_date"],debut["date"],reference)
        out.append(row)
    return {"reference":reference,"inventory_snapshot":snapshot,"date_numerology":date_numerology(reference),
            "inventory":len(inventory),"birthdays":sum(r["birthday_status"]=="ESPN_OBSERVED" for r in out),
            "verified_debuts":sum(r["debut_status"]!="PENDING" for r in out),
            "scope":"CALENDAR_ONLY_NOT_PREDICTIONS","players":out}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--reference",required=True)
    p.add_argument("--report",type=Path,required=True)
    args=p.parse_args()
    db=connect_history(args.db)
    try:
        report=build_date_report(db,args.reference)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print("DATE REPORT:",json.dumps({k:v for k,v in report.items() if k!="players"}),flush=True)
        for row in report["players"]:
            if row["espn_player_id"] in DEBUT_EVIDENCE:
                print("DATE SAMPLE:",json.dumps(row,ensure_ascii=False),flush=True)
    finally:
        db.close()

if __name__=="__main__":
    main()
