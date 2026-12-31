"""Official NBA career totals as independent full-season GP evidence."""
from datetime import date
from numbers import Integral


def fetch_career(nba_player_id):
    from nba_api.stats.endpoints import playercareerstats
    response = playercareerstats.PlayerCareerStats(player_id=int(nba_player_id),timeout=60)
    return response.get_normalized_dict()


def season_gp(payload, *, nba_player_id, season_end, season_type, cutoff):
    if type(cutoff) is not date or cutoff < date(season_end,8,1):
        raise ValueError("Only completed historical seasons supported")
    tables = {"REGULAR":"SeasonTotalsRegularSeason","PLAYOFFS":"SeasonTotalsPostSeason"}
    if season_type not in tables:
        raise ValueError("Unsupported competition")
    season = f"{season_end-1}-{season_end%100:02d}"
    rows = [r for r in payload[tables[season_type]] if r["SEASON_ID"]==season]
    if not rows:
        return None
    if any(str(r["PLAYER_ID"])!=str(nba_player_id) for r in rows):
        raise ValueError("Player identity mismatch")
    totals = [r for r in rows if str(r["TEAM_ID"])=="0" or r.get("TEAM_ABBREVIATION")=="TOT"]
    if len(totals)==1:
        row=totals[0]
    elif not totals and len(rows)==1:
        row=rows[0]
    else:
        raise ValueError("Ambiguous multi-team season totals")
    gp=row["GP"]
    if isinstance(gp,bool) or not isinstance(gp,Integral) or gp<0:
        raise ValueError("Invalid GP")
    return {"nba_player_id":str(nba_player_id),"season_end":season_end,
            "season_type":season_type,"expected_games":int(gp),
            "reference":"https://stats.nba.com/stats/playercareerstats",
            "source":"NBA_PLAYER_CAREER_STATS","scope":"FULL_SEASON",
            "point_in_time_verified":False}
