"""Correcciones revisadas en fichas oficiales NBA; no son respuestas CDN.
Se conserva el dato original ESPN y la evidencia de la revisión por partido.
"""
from data.nba_history_crosscheck import CASES, NBA_ID, CLEVELAND

# Revisión de fichas oficiales, 2026-12-30. Solo los tres conflictos confirmados.
REFERENCES = {
    "400974800": ("https://www.nba.com/watch/video/2017/10/24/0021700049-chi-cle-recap",
                  "https://www.nba.com/games?date=2017-10-24"),
    "400975785": ("https://www.nba.com/game/0021701039/box-score",
                  "https://statsdmz.nba.com/pdfs/20180317/20180317_CLECHI.pdf"),
    "400975877": ("https://www.nba.com/game/0021701131/box-score",),
}
ESPN_TEAMS = {1610612741: "4", 1610612740: "3"}


def reviewed_lebron_corrections(records):
    """Valida contexto y valor original; nunca ajusta automáticamente un total."""
    by_id = {row["event_id"]: row for row in records}
    if len(by_id) != len(records):
        raise ValueError("IDs duplicados en revisión.")
    result = []
    for espn, nba, day, rival, location, dd in CASES:
        if espn not in REFERENCES:
            continue
        row = by_id.get(espn)
        expected = {"espn_player_id": "1966", "season_end": 2018,
                    "season_type": "REGULAR", "game_date": day, "team_id": "5",
                    "opponent_id": ESPN_TEAMS[rival], "location": location,
                    "source": "ESPN_BOXSCORE"}
        if row is None or any(row.get(k) != v for k, v in expected.items()):
            raise ValueError(f"Contexto incompatible con revisión oficial: {espn}")
        if type(row["dd"]) is not int or row["dd"] not in (0, 1):
            raise ValueError(f"DD original inválido: {espn}")
        if row["dd"] == dd:
            continue
        result.append({"espn_player_id": "1966", "event_id": espn,
                       "nba_player_id": NBA_ID, "nba_game_id": nba,
                       "original_dd": row["dd"], "corrected_dd": dd,
                       "evidence_source": "NBA_OFFICIAL_MANUAL_REVIEW",
                       "reference": " | ".join(REFERENCES[espn]),
                       "review_date": "2026-12-30"})
    return result


def save_reviewed_corrections(db, corrections):
    """Solo se aplica al dato exacto guardado; conserva su valor de origen."""
    with db:
        for entry in corrections:
            row = db.execute(
                "SELECT dd FROM player_games WHERE espn_player_id=? AND event_id=?",
                (entry["espn_player_id"], entry["event_id"])).fetchone()
            if row is None or row["dd"] != entry["original_dd"]:
                raise ValueError("Dato original no coincide con revisión.")
            db.execute("""INSERT INTO game_dd_reconciliation
                (espn_player_id,event_id,nba_player_id,nba_game_id,original_dd,
                 corrected_dd,evidence_source,reference,review_date)
                 VALUES (:espn_player_id,:event_id,:nba_player_id,:nba_game_id,:original_dd,
                 :corrected_dd,:evidence_source,:reference,:review_date)""", entry)
