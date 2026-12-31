"""Public ESPN roster bios and career-season discovery, for the frozen active inventory.

Season selectors are navigation evidence, not proof of participation or debut.
The existing season certificates remain the sole source of verified debut dates.
"""
import argparse
from collections import Counter
from datetime import date, datetime
import json
from pathlib import Path
import re
import unicodedata

from data.history_batch import CachedESPN, ET
from data.history_index import init_index, fetch_gamelog, parse_index, store_index
from data.history_store import connect_history, iso_date

SCHEMA = """
CREATE TABLE IF NOT EXISTS player_profile_observation (
    espn_player_id TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    full_name TEXT NOT NULL,
    birth_date TEXT,
    roster_team_id TEXT NOT NULL,
    source_url TEXT NOT NULL,
    name_status TEXT NOT NULL,
    PRIMARY KEY(espn_player_id,snapshot_date)
);
CREATE TABLE IF NOT EXISTS career_season_options (
    espn_player_id TEXT NOT NULL,
    cutoff TEXT NOT NULL,
    season_end INTEGER NOT NULL,
    source TEXT NOT NULL,
    PRIMARY KEY(espn_player_id,cutoff,season_end)
);
CREATE TABLE IF NOT EXISTS career_discovery_audit (
    espn_player_id TEXT NOT NULL,
    cutoff TEXT NOT NULL,
    status TEXT NOT NULL,
    audit_json TEXT NOT NULL,
    PRIMARY KEY(espn_player_id,cutoff)
);
"""


def init_profiles(db):
    db.executescript(SCHEMA)
    init_index(db)


def name_key(value):
    value=unicodedata.normalize("NFKD",str(value).casefold())
    value="".join(c for c in value if not unicodedata.combining(c))
    value=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",value)
    return re.sub(r"[^a-z0-9]","",value)


def birth_date(value, snapshot):
    if value is None or value=="":
        return None
    # Birth dates are civil dates, not NBA game timestamps.
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T.*)?",value):
        raise ValueError("Unknown DOB format.")
    day=iso_date(value[:10])
    if not "1900-01-01"<=day<snapshot:
        raise ValueError("DOB outside supported range.")
    return day


def parse_rosters(team_rosters, inventory, snapshot):
    candidates={str(r["espn_player_id"]):r for r in inventory if r["espn_player_id"]}
    records, issues, seen = [], [], set()
    for team_id, payload in team_rosters:
        athletes=payload.get("athletes")
        if not isinstance(athletes,list):
            raise ValueError(f"Roster {team_id} lacks athletes list.")
        reported=payload.get("team") or {}
        if reported.get("id") is not None and str(reported["id"])!=str(team_id):
            raise ValueError("Roster returned another team.")
        for athlete in athletes:
            aid=str(athlete.get("id") or "")
            if not aid or aid in seen:
                raise ValueError("Missing or duplicate roster ID.")
            seen.add(aid)
            if aid not in candidates:
                continue
            name=athlete.get("fullName") or athlete.get("displayName")
            if not name:
                issues.append({"espn_player_id":aid,"issue":"NAME_MISSING"}); continue
            match=name_key(name)==name_key(candidates[aid]["full_name"])
            try:
                dob=birth_date(athlete.get("dateOfBirth") or athlete.get("birthDate"),snapshot)
            except ValueError as error:
                dob=None
                issues.append({"espn_player_id":aid,"issue":str(error)})
            records.append({"espn_player_id":aid,"snapshot_date":snapshot,"full_name":name,
                "birth_date":dob,"roster_team_id":str(team_id),
                "source_url":f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/roster",
                "name_status":"ESPN_NAME_MATCH" if match else "NAME_REVIEW"})
    return records, issues


def collect_rosters(fetch, inventory, snapshot):
    payload=fetch("teams",{})
    teams=payload["sports"][0]["leagues"][0]["teams"]
    ids=[str(t["team"]["id"]) for t in teams]
    if len(ids)!=30 or len(set(ids))!=30:
        raise ValueError("Expected 30 distinct ESPN NBA teams.")
    return parse_rosters([(tid,fetch(f"teams/{tid}/roster",{})) for tid in ids],inventory,snapshot)


def save_profiles(db, records):
    with db:
        db.executemany("""INSERT INTO player_profile_observation VALUES (:espn_player_id,:snapshot_date,
            :full_name,:birth_date,:roster_team_id,:source_url,:name_status)
            ON CONFLICT(espn_player_id,snapshot_date) DO UPDATE SET
            full_name=excluded.full_name,birth_date=excluded.birth_date,roster_team_id=excluded.roster_team_id,
            source_url=excluded.source_url,name_status=excluded.name_status""",records)


def season_options(payload, current_year):
    filters=payload.get("filters")
    if isinstance(filters,dict):
        filters=[{"name":k,**v} for k,v in filters.items() if isinstance(v,dict)]
    if not isinstance(filters,list):
        raise ValueError("No season selector list.")
    selected=[f for f in filters if isinstance(f,dict) and any(
        str(f.get(k,"")).strip().casefold() in ("season","seasons","year") for k in ("name","displayName","id","type"))]
    if len(selected)!=1:
        raise ValueError(f"Unknown season selector: {[(f.get('name'),f.get('displayName'),list(f)) for f in filters if isinstance(f,dict)]}")
    options=selected[0].get("options")
    if not isinstance(options,list):
        raise ValueError(f"Missing season options; fields={sorted(selected[0])}")
    years=set()
    for item in options:
        if not isinstance(item,dict):
            raise ValueError("Season option not an object.")
        value=str(item.get("value") or item.get("id") or "")
        label=str(item.get("displayValue") or item.get("label") or item.get("displayName") or "")
        if not re.fullmatch(r"\d{4}",value):
            raise ValueError(f"Unknown season option format: {value!r}, {label!r}")
        year=int(value)
        if not 1900<=year<=current_year+1:
            raise ValueError("Season value out of range.")
        # If a season range is present validate convention (ending year).
        pattern=re.fullmatch(r"(\d{4})\s*[-–/]\s*(\d{2}|\d{4})",label)
        if pattern and (int(pattern[1])!=year-1 or int(pattern[2])!=(year if len(pattern[2])==4 else year%100)):
            raise ValueError(f"Season value/label conflict: {value} {label}")
        if 2004<=year<=current_year:
            years.add(year)
    if not years:
        raise ValueError("No season options in project scope.")
    return sorted(years)


def discover_player(db, aid, year, cutoff, fetch):
    result={"espn_player_id":aid,"status":"SOURCE_ERROR","seasons":[]}
    try:
        payload=fetch(aid,year)
        try:
            years=season_options(payload,year)
            result.update(status="OPTIONS_FOUND",seasons=years)
        except ValueError as error:
            result["selector_error"]=str(error)
        # Reuse the same response to index the current season. Never infer a zero.
        try:
            rows,skipped=parse_index(payload,year,cutoff)
            result["index_status"]=store_index(db,aid,year,cutoff,rows,skipped)["status"]
        except Exception as error:
            result["index_status"]="UNVERIFIED"
            result["index_error"]=str(error)
            if set(payload)=={"filters"}:
                result["filter_only_response"]=True
        if result["seasons"]:
            with db:
                db.execute("DELETE FROM career_season_options WHERE espn_player_id=? AND cutoff=?",(aid,cutoff))
                db.executemany("INSERT INTO career_season_options VALUES (?,?,?,?)",
                    [(aid,cutoff,y,"ESPN_GAMELOG_FILTER") for y in result["seasons"]])
    except Exception as error:
        result["error"]=str(error)
    with db:
        db.execute("""INSERT INTO career_discovery_audit VALUES (?,?,?,?)
            ON CONFLICT(espn_player_id,cutoff) DO UPDATE SET status=excluded.status,audit_json=excluded.audit_json""",
            (aid,cutoff,result["status"],json.dumps(result)))
    return result


def pending_players(db,cutoff,year,limit):
    return [r[0] for r in db.execute("""SELECT i.espn_player_id FROM active_inventory i
        WHERE i.snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)
        AND i.espn_player_id IS NOT NULL
        AND NOT EXISTS(SELECT 1 FROM career_discovery_audit p WHERE p.espn_player_id=i.espn_player_id AND p.cutoff=? AND p.status='OPTIONS_FOUND')
        ORDER BY EXISTS(SELECT 1 FROM career_discovery_audit d WHERE d.espn_player_id=i.espn_player_id AND d.cutoff=?),
        EXISTS(SELECT 1 FROM gamelog_index_audit a WHERE a.espn_player_id=i.espn_player_id AND a.cutoff=? AND a.season_end=?),
        i.candidate_key LIMIT ?""",(cutoff,cutoff,cutoff,year,limit))]


def pending_seasons(db,cutoff,year,limit):
    return [(r[0],r[1]) for r in db.execute("""SELECT p.espn_player_id,p.season_end FROM career_season_options p
        WHERE p.cutoff=? AND p.season_end<?
        AND EXISTS(SELECT 1 FROM active_inventory i WHERE i.espn_player_id=p.espn_player_id
          AND i.snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory))
        AND NOT EXISTS(SELECT 1 FROM gamelog_index_audit a WHERE a.espn_player_id=p.espn_player_id
          AND a.season_end=p.season_end AND a.cutoff=p.cutoff AND a.status!='SOURCE_ERROR')
        ORDER BY EXISTS(SELECT 1 FROM gamelog_index_audit a WHERE a.espn_player_id=p.espn_player_id AND a.season_end=p.season_end AND a.cutoff=p.cutoff),
        p.season_end,p.espn_player_id LIMIT ?""",(cutoff,year,limit))]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--cutoff",required=True)
    p.add_argument("--season",type=int,required=True)
    p.add_argument("--limit",type=int,default=60)
    p.add_argument("--history-limit",type=int,default=20)
    p.add_argument("--sample",action="append",default=[])
    args=p.parse_args()
    cutoff=iso_date(args.cutoff)
    if not 0<=args.limit<=100 or not 0<=args.history_limit<=100 or cutoff>=datetime.now(ET).date().isoformat():
        p.error("Invalid batch limits or cutoff.")
    db=connect_history(args.db)
    try:
        init_profiles(db)
        snapshot=db.execute("SELECT MAX(snapshot_date) FROM active_inventory").fetchone()[0]
        inventory=[dict(r) for r in db.execute("SELECT * FROM active_inventory WHERE snapshot_date=?",(snapshot,))]
        if not inventory:
            raise ValueError("No active inventory.")
        records,issues=collect_rosters(CachedESPN(args.cache),inventory,datetime.now(ET).date().isoformat())
        save_profiles(db,records)
        active={r["espn_player_id"] for r in inventory if r["espn_player_id"]}
        if any(aid not in active for aid in args.sample):
            raise ValueError("Sample not in active inventory.")
        tasks=list(dict.fromkeys([*args.sample,*pending_players(db,cutoff,args.season,args.limit)]))
        diagnostics=[]
        for aid in tasks:
            result=discover_player(db,aid,args.season,cutoff,fetch_gamelog)
            diagnostics.append(result)
            print("CAREER DISCOVERY:",json.dumps(result),flush=True)
        historical=[]
        for aid,year in pending_seasons(db,cutoff,args.season,args.history_limit):
            try:
                rows,skipped=parse_index(fetch_gamelog(aid,year),year,cutoff)
                result=store_index(db,aid,year,cutoff,rows,skipped)
            except Exception as error:
                result={"espn_player_id":aid,"season_end":year,"status":"SOURCE_ERROR","error":str(error)}
                with db:
                    db.execute("INSERT OR IGNORE INTO gamelog_index_audit VALUES (?,?,?,?,?)",
                               (aid,year,cutoff,"SOURCE_ERROR",json.dumps(result)))
            historical.append(result)
            print("CAREER INDEX:",json.dumps({k:v for k,v in result.items() if k not in
                ("conflicts","missing_from_index","missing_from_observations")}),flush=True)
        bios={r["espn_player_id"]:r for r in records}
        discoveries={r["espn_player_id"]:r["status"] for r in db.execute(
            "SELECT espn_player_id,status FROM career_discovery_audit WHERE cutoff=?",(cutoff,))}
        coverage=[]
        for r in inventory:
            aid=r["espn_player_id"]
            bio=bios.get(aid,{})
            coverage.append({"name":r["full_name"],"candidate_key":r["candidate_key"],
                "espn_player_id":aid,"birth_date":bio.get("birth_date") if bio.get("name_status")=="ESPN_NAME_MATCH" else None,
                "bio_status":bio.get("name_status","NO_ROSTER_MATCH" if aid else "NO_ESPN_ID"),
                "season_status":discoveries.get(aid,"PENDING") if aid else "NO_ESPN_ID",
                "career_complete":False})
        result={"scope":"PARTIAL_ONLY","inventory":len(inventory),"roster_matches":len(records),
            "birth_dates":sum(bool(r["birth_date"]) for r in coverage),
            "season_status":dict(Counter(r["season_status"] for r in coverage)),
            "season_options":db.execute("SELECT COUNT(*) FROM career_season_options WHERE cutoff=?",(cutoff,)).fetchone()[0],
            "indexed_rows":db.execute("SELECT COUNT(*) FROM gamelog_index").fetchone()[0],
            "database_games":db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0],
            "integrity":db.execute("PRAGMA integrity_check").fetchone()[0],
            "coverage":coverage,"issues":issues,"discovery":diagnostics,"historical":historical}
        args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False))
        print("PROFILE RESULT:",json.dumps({k:v for k,v in result.items() if k not in ("coverage","issues","discovery","historical")}),flush=True)
        return int(result["integrity"]!="ok" or any(r["status"]=="SOURCE_ERROR" for r in diagnostics+historical))
    finally:
        db.close()


if __name__=="__main__":
    raise SystemExit(main())
