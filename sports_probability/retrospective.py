"""Retrospective evidence only; never certify historical point-in-time availability."""
import json
from datetime import date, timedelta


def verify_prefix(db, *, aid, year, kind, target_date):
    if type(target_date) is not date or kind not in ("REGULAR","PLAYOFFS"):
        raise ValueError("Invalid target")
    cutoff = str(target_date-timedelta(days=1))
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"gamelog_index","gamelog_index_audit"} <= tables:
        return {"status":"NO_INDEX"}
    anchors = db.execute("""SELECT cutoff,expected_games,reference FROM season_coverage
        WHERE espn_player_id=? AND season_end=? AND season_type=?
        AND cutoff>=? AND status='COUNT_RECONCILED' AND observed_games=expected_games
        ORDER BY cutoff""",(aid,year,kind,cutoff)).fetchall()
    fields = "event_id,game_date,opponent_id,location,dd"
    for anchor,expected,reference in anchors:
        if not reference:
            continue
        audit = db.execute("""SELECT status,audit_json FROM gamelog_index_audit
            WHERE espn_player_id=? AND season_end=? AND cutoff=?""",(aid,year,anchor)).fetchone()
        if not audit or audit[0]!="INDEXED_PARTIAL":
            continue
        skipped = json.loads(audit[1]).get("skipped",{})
        if skipped.get("unrecognized_block") or skipped.get("empty_response"):
            continue
        indexed = {tuple(r) for r in db.execute(f"""SELECT {fields} FROM gamelog_index
            WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?
            AND game_date<=?""",(aid,year,kind,anchor,anchor))}
        observed = {tuple(r) for r in db.execute(f"""SELECT {fields} FROM effective_player_games
            WHERE espn_player_id=? AND season_end=? AND season_type=? AND game_date<=?""",
            (aid,year,kind,anchor))}
        if len(indexed)!=expected or indexed!=observed:
            continue
        late = db.execute("""SELECT 1 FROM game_dd_reconciliation r JOIN player_games g
            USING (espn_player_id,event_id) WHERE g.espn_player_id=? AND g.season_end=?
            AND g.season_type=? AND g.game_date<=? AND r.review_date>? LIMIT 1""",
            (aid,year,kind,cutoff,cutoff)).fetchone()
        if late:
            continue
        prefix = sorted((r for r in observed if r[1]<=cutoff),key=lambda r:(r[1],r[0]))
        return {"status":"RETROSPECTIVE_PREFIX_MATCHED","anchor":anchor,
                "reference":reference,"games":len(prefix),"dd":sum(r[4] for r in prefix),
                "point_in_time_verified":False}
    return {"status":"NO_VERIFIED_ANCHOR","point_in_time_verified":False}
