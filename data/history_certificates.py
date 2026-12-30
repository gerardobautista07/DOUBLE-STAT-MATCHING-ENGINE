"""Certificados explícitos de temporadas piloto con fuentes oficiales externas.

No certifica carreras ni extrapola muestras. Los DD oficiales NBA usan cinco
categorías; se registra la comparación con el conteo de tres del proyecto.
"""
import argparse
import json
from pathlib import Path
from data.history_store import connect_history, store_season, iso_date
from data.history_index import init_index, compare_observed
from data.history_queries import query_dd

REFERENCE = "https://cdn.nba.com/teams/uploads/sites/1610612760/2023/10/mediaguide-2324.pdf"


def certify_giddey_rookie(db, cutoff):
    cutoff = iso_date(cutoff)
    aid,year,kind = "4871145",2022,"REGULAR"
    index=[dict(r) for r in db.execute("""SELECT * FROM gamelog_index
        WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?""",(aid,year,kind,cutoff))]
    rows=[dict(r) for r in db.execute("""SELECT * FROM player_games
        WHERE espn_player_id=? AND season_end=? AND season_type=? AND game_date<=?""",(aid,year,kind,cutoff))]
    if len(index)!=54 or len(rows)!=54 or sum(r["dd"] for r in rows)!=16:
        raise ValueError("Conteos no coinciden con referencia oficial 54/16.")
    if any(r["source"]!="ESPN_BOXSCORE" for r in rows):
        raise ValueError("Se necesitan los 54 Box Scores.")
    # Compare regular only, never count playoff events as regular.
    by_id={r["event_id"]:r for r in rows}
    fields=("game_date","season_type","opponent_id","location","dd")
    if set(by_id)!={r["event_id"] for r in index} or any(
            any(r[k]!=by_id[r["event_id"]][k] for k in fields) for r in index):
        raise ValueError("Índice y Box Scores discrepan.")
    debut=min(r["game_date"] for r in rows)
    if debut!="2021-10-20":
        raise ValueError("Primera aparición no coincide con debut documentado.")
    store_season(db,aid,year,kind,cutoff,rows,54,REFERENCE)
    stats=query_dd(db,aid,[year],[kind],cutoff)
    if stats["dd"]!=16:
        raise ValueError("DD efectivo no coincide.")
    db.execute("""CREATE TABLE IF NOT EXISTS season_reference_audit (
        espn_player_id TEXT NOT NULL, season_end INTEGER NOT NULL, season_type TEXT NOT NULL,
        cutoff TEXT NOT NULL, games INTEGER NOT NULL, project_dd INTEGER NOT NULL,
        official_dd INTEGER NOT NULL, verified_debut_date TEXT, reference TEXT NOT NULL,
        PRIMARY KEY (espn_player_id,season_end,season_type,cutoff))""")
    with db:
        db.execute("""INSERT INTO season_reference_audit VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(espn_player_id,season_end,season_type,cutoff) DO UPDATE SET
            games=excluded.games,project_dd=excluded.project_dd,official_dd=excluded.official_dd,
            verified_debut_date=excluded.verified_debut_date,reference=excluded.reference""",
            (aid,year,kind,cutoff,54,16,16,debut,REFERENCE))
    return {**stats,"official_dd":16,"verified_debut_date":debut,"official_reference":REFERENCE,
            "note":"DD del proyecto (3 categorías) coincide en conteo con DD oficial (5 categorías).",
            "career_complete":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--cutoff",required=True)
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    db=connect_history(args.db)
    try:
        init_index(db)
        result=certify_giddey_rookie(db,args.cutoff)
        args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False))
        print("SEASON CERTIFICATE:",json.dumps(result,ensure_ascii=False),flush=True)
    finally:
        db.close()


if __name__=="__main__":
    main()
