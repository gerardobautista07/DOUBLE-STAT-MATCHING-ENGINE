"""Almacenamiento histórico DD. SQLite local; sin peticiones de red.

No importa automáticamente el JSON legado (solo DD positivos).
Una temporada incompleta nunca se convierte en un total certificado.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo
import sqlite3
from data.season_calendar import in_season


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS active_inventory (
    snapshot_date TEXT NOT NULL,
    candidate_key TEXT NOT NULL,
    nba_player_id INTEGER,
    espn_player_id TEXT,
    full_name TEXT NOT NULL,
    nba_team_id INTEGER,
    espn_team_id TEXT,
    identity_status TEXT NOT NULL,
    PRIMARY KEY (snapshot_date, candidate_key),
    UNIQUE (snapshot_date, nba_player_id),
    UNIQUE (snapshot_date, espn_player_id),
    CHECK (nba_player_id IS NOT NULL OR espn_player_id IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS season_coverage (
    espn_player_id TEXT NOT NULL,
    season_end INTEGER NOT NULL CHECK (season_end >= 2004),
    season_type TEXT NOT NULL CHECK (season_type IN ('REGULAR','PLAYOFFS')),
    cutoff TEXT NOT NULL,
    observed_games INTEGER NOT NULL CHECK (observed_games >= 0),
    expected_games INTEGER CHECK (expected_games >= 0),
    reference TEXT,
    status TEXT NOT NULL CHECK (status IN ('PARTIAL','COUNT_RECONCILED')),
    PRIMARY KEY (espn_player_id, season_end, season_type, cutoff),
    CHECK (status != 'COUNT_RECONCILED' OR
           (expected_games IS NOT NULL AND expected_games = observed_games AND reference IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS player_games (
    espn_player_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    season_end INTEGER NOT NULL CHECK (season_end >= 2004),
    season_type TEXT NOT NULL CHECK (season_type IN ('REGULAR','PLAYOFFS')),
    game_date TEXT NOT NULL,
    game_timestamp TEXT NOT NULL,
    team_id TEXT NOT NULL,
    opponent_id TEXT NOT NULL,
    location TEXT NOT NULL CHECK (location IN ('HOME','AWAY')),
    dd INTEGER NOT NULL CHECK (dd IN (0,1)),
    source TEXT NOT NULL CHECK (source IN ('ESPN_GAMELOG','ESPN_BOXSCORE')),
    PRIMARY KEY (espn_player_id, event_id),
    CHECK (team_id != opponent_id)
);
CREATE TABLE IF NOT EXISTS game_dd_reconciliation (
    espn_player_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    nba_player_id INTEGER NOT NULL,
    nba_game_id TEXT NOT NULL,
    original_dd INTEGER NOT NULL CHECK (original_dd IN (0,1)),
    corrected_dd INTEGER NOT NULL CHECK (corrected_dd IN (0,1)),
    evidence_source TEXT NOT NULL,
    reference TEXT NOT NULL,
    review_date TEXT NOT NULL,
    PRIMARY KEY (espn_player_id, event_id),
    FOREIGN KEY (espn_player_id,event_id) REFERENCES player_games (espn_player_id,event_id),
    CHECK (original_dd != corrected_dd)
);
CREATE TABLE IF NOT EXISTS arena_fixture(
    day TEXT, home TEXT, away TEXT, gid TEXT, PRIMARY KEY(day,home,away));
CREATE TABLE IF NOT EXISTS game_arena(
    gid TEXT PRIMARY KEY, day TEXT NOT NULL, name TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS official_review (
    espn_player_id TEXT NOT NULL, nba_id INTEGER NOT NULL, gid TEXT NOT NULL,
    game_date TEXT NOT NULL, season_end INTEGER NOT NULL, season_type TEXT NOT NULL,
    team_id TEXT NOT NULL, opponent_id TEXT NOT NULL, location TEXT NOT NULL,
    dd INTEGER CHECK(dd IN (0,1)), action TEXT NOT NULL CHECK(action IN ('ADD','EXCLUDE','MATCH','CORRECT')),
    event_id TEXT NOT NULL, PRIMARY KEY(espn_player_id,gid), UNIQUE(espn_player_id,event_id),
    CHECK(team_id!=opponent_id AND location IN ('HOME','AWAY')),
    CHECK((dd IS NULL)=(action='EXCLUDE'))
);
CREATE TABLE IF NOT EXISTS archive_check(
    pid TEXT, cutoff TEXT, debut TEXT, debut_game TEXT, archive_count INTEGER,
    compared INTEGER, details TEXT, PRIMARY KEY(pid,cutoff));
CREATE INDEX IF NOT EXISTS idx_player_day ON player_games(espn_player_id,game_date);
CREATE VIEW IF NOT EXISTS effective_player_games AS
SELECT g.espn_player_id,g.event_id,g.season_end,g.season_type,COALESCE(a.game_date,g.game_date) AS game_date,
       CASE WHEN a.game_date!=g.game_date THEN NULL ELSE g.game_timestamp END AS game_timestamp,g.team_id,g.opponent_id,g.location,
       COALESCE(r.corrected_dd,a.dd,g.dd) AS dd,
       COALESCE(r.evidence_source,CASE WHEN a.action='CORRECT' THEN 'NBA_BOXSCORE' ELSE g.source END) AS source
FROM player_games g LEFT JOIN game_dd_reconciliation r
ON r.espn_player_id=g.espn_player_id AND r.event_id=g.event_id
LEFT JOIN official_review a ON a.espn_player_id=g.espn_player_id AND a.event_id=g.event_id
WHERE a.action IS NULL OR a.action!='EXCLUDE'
UNION ALL
SELECT espn_player_id,event_id,season_end,season_type,game_date,NULL,team_id,opponent_id,location,dd,'NBA_BOXSCORE'
FROM official_review a WHERE action='ADD' AND NOT EXISTS
(SELECT 1 FROM player_games g WHERE g.espn_player_id=a.espn_player_id AND g.game_date=a.game_date);
CREATE INDEX IF NOT EXISTS idx_player_games_query ON player_games
    (espn_player_id, season_end, season_type, game_date, location, opponent_id);
"""


def connect_history(path):
    """Crea o abre la base indicada; el llamador decide dónde persistirla."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    view=connection.execute("SELECT sql FROM sqlite_master WHERE type='view' AND name='effective_player_games'").fetchone()
    migration="DROP VIEW effective_player_games;" if view and "COALESCE(a.game_date" not in view[0] else ""
    connection.executescript("PRAGMA foreign_keys=ON; PRAGMA recursive_triggers=ON; BEGIN;"+migration+SCHEMA+"COMMIT;")
    return connection


def iso_date(value):
    if not isinstance(value, str):
        raise ValueError("Fecha debe ser texto ISO.")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Fecha debe usar YYYY-MM-DD.")
    return value


def save_inventory(connection, snapshot_date, inventory):
    """Conserva candidatos NBA-only, ESPN-only y coincidencias provisionales."""
    snapshot_date = iso_date(snapshot_date)
    rows = []
    for player in inventory:
        nba_id, espn_id = player.get("nba_player_id"), player.get("espn_player_id")
        if nba_id is None and not espn_id:
            raise ValueError("Candidato sin identidad.")
        key = f"NBA:{nba_id}" if nba_id is not None else f"ESPN:{espn_id}"
        rows.append((snapshot_date, key, nba_id, espn_id, player["full_name"],
                     player.get("nba_team_id"), player.get("espn_team_id"), player["identity_status"]))
    if not rows:
        raise ValueError("Inventario vacío.")
    with connection:
        connection.execute("DELETE FROM active_inventory WHERE snapshot_date = ?", (snapshot_date,))
        connection.executemany("INSERT INTO active_inventory VALUES (?,?,?,?,?,?,?,?)", rows)


def store_season(connection, athlete_id, season_end, season_type, cutoff, records,
                 expected_games=None, reference=None):
    """Inserta registros verificados y concilia conteo cuando existe referencia.

    COUNT_RECONCILED indica igualdad de conteos, no verificación integral
    de identidad, fecha de debut ni totalidad de carrera.
    """
    if athlete_id is None or not str(athlete_id).strip():
        raise ValueError("Identificador ESPN ausente.")
    athlete_id = str(athlete_id)
    cutoff = iso_date(cutoff)
    if not athlete_id or season_end < 2004 or season_type not in ("REGULAR", "PLAYOFFS"):
        raise ValueError("Identificador o temporada inválida.")
    if expected_games is not None and (type(expected_games) is not int or expected_games < 0 or not reference):
        raise ValueError("Conteo esperado inválido o sin referencia.")
    data = []
    seen = set()
    for record in records:
        event = record["event_id"]
        day = iso_date(record["game_date"])
        if (not event or event in seen or str(record["espn_player_id"]) != athlete_id or
            record["season_end"] != season_end or record["season_type"] != season_type or
            (day > cutoff or not in_season(day, season_end, season_type)) or
            type(record["dd"]) is not int or record["dd"] not in (0, 1)):
            raise ValueError("Registro duplicado, fuera de alcance o inválido.")
        if not all(isinstance(record[k], str) and record[k] for k in
                   ("game_timestamp", "team_id", "opponent_id", "source", "location")):
            raise ValueError("Registro sin contexto o procedencia.")
        timestamp = datetime.fromisoformat(record["game_timestamp"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat() != day:
            raise ValueError("Fecha Eastern inconsistente con timestamp.")
        seen.add(event)
        data.append((athlete_id, event, season_end, season_type, day, record["game_timestamp"],
                     record["team_id"], record["opponent_id"], record["location"], record["dd"], record["source"]))
    status = "COUNT_RECONCILED" if expected_games is not None and expected_games == len(data) else "PARTIAL"
    with connection:
        active = connection.execute(
            """SELECT 1 FROM active_inventory WHERE espn_player_id=?
               AND snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)""", (athlete_id,)
        ).fetchone()
        if active is None:
            raise ValueError("Jugador ausente del inventario activo ESPN vigente.")
        # No sobreescribir encuentros conflictivos ni borrar temporadas previamente recuperadas.
        for row in data:
            old = connection.execute(
                "SELECT * FROM player_games WHERE espn_player_id=? AND event_id=?", row[:2]).fetchone()
            if old is not None and tuple(old)[:10] != row[:10]:
                raise ValueError(f"Conflicto con registro persistido: {row[1]}")
            if old is None:
                # Un nuevo partido anterior a otro corte vuelve obsoleto ese conteo.
                connection.execute("""DELETE FROM season_coverage WHERE espn_player_id=? AND season_end=?
                    AND season_type=? AND cutoff>=?""", (athlete_id, season_end, season_type, row[4]))
                connection.execute("INSERT INTO player_games VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
        count = connection.execute(
            """SELECT COUNT(*) FROM player_games WHERE espn_player_id=? AND season_end=?
               AND season_type=? AND game_date<=?""", (athlete_id, season_end, season_type, cutoff)).fetchone()[0]
        if count != len(data):
            raise ValueError("La importación no contiene todos los registros previamente persistidos al corte.")
        connection.execute(
            """INSERT INTO season_coverage VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(espn_player_id,season_end,season_type,cutoff) DO UPDATE SET
               observed_games=excluded.observed_games, expected_games=excluded.expected_games,
               reference=excluded.reference, status=excluded.status""",
            (athlete_id, season_end, season_type, cutoff, count, expected_games, reference, status))
    return {"observed_games": count, "expected_games": expected_games, "status": status}

