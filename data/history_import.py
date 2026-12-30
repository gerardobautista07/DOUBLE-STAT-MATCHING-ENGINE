"""Carga de una temporada piloto reconstruida por Box Scores a una SQLite nueva.

Usa exclusivamente artefactos de la ejecución piloto y una referencia de conteo
independiente. No carga producción ni declara la carrera del jugador completa.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import os

from data.history_store import connect_history, save_inventory, store_season
from data.history_queries import query_dd
from data.history_reconciliation import reviewed_lebron_corrections, save_reviewed_corrections

PILOT_PLAYER = "1966"
PILOT_SEASON = 2018
PILOT_TYPE = "REGULAR"
PILOT_EXPECTED = 82
# El registro oficial de Cleveland es comparable: LeBron nunca alcanzó 10 STL ni BLK.
PILOT_EXPECTED_DD = 52
PILOT_DD_REFERENCE = "https://cdn.nba.com/teams/uploads/sites/1610612739/2025/02/250212-cletor-notes.pdf"
PILOT_REFERENCE = "https://www.basketball-reference.com/tools/share.fcgi?id=nFXjH"
CONTEXT_FIELDS = ("event_id", "game_date", "game_timestamp", "team_id", "opponent_id", "location", "season_type")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_pilot_bundle(directory, reviewed=False):
    directory = Path(directory)
    bundle = read_json(directory / "lebron-2018-regular-verified.json")
    schedule = read_json(directory / "cleveland-2018-schedule.json")
    audit = read_json(directory / "lebron-2018-audit.json")
    expected = {
        "espn_player_id": PILOT_PLAYER, "season_end": PILOT_SEASON,
        "season_type": PILOT_TYPE, "expected_games": PILOT_EXPECTED,
        "reference": PILOT_REFERENCE, "definition": "PTS_REB_AST_2_OF_3",
    }
    if not isinstance(bundle, dict) or any(bundle.get(k) != v for k,v in expected.items()):
        raise ValueError("Artefacto no corresponde a la temporada piloto.")
    if (not isinstance(audit, dict) or audit.get("expected_games") != PILOT_EXPECTED or
        audit.get("schedule_games") != PILOT_EXPECTED or audit.get("verified_boxscores") != PILOT_EXPECTED or
        audit.get("errors") != []):
        raise ValueError("Auditoría incompleta; no se importa.")
    records = bundle.get("records")
    if not isinstance(records, list) or not isinstance(schedule, list):
        raise ValueError("Artefactos sin registros o calendario.")
    if len(records) != PILOT_EXPECTED or len(schedule) != PILOT_EXPECTED:
        raise ValueError("Conteo de registros o calendario incompleto.")
    schedule_by_id = {row["event_id"]: row for row in schedule}
    ids = {row["event_id"] for row in records}
    if len(schedule_by_id) != PILOT_EXPECTED or len(ids) != PILOT_EXPECTED or ids != set(schedule_by_id):
        raise ValueError("IDs del calendario y registros incompatibles.")
    if len({row["game_date"] for row in records}) != PILOT_EXPECTED:
        raise ValueError("Fechas de partido duplicadas.")
    for row in records:
        context = schedule_by_id[row["event_id"]]
        if any(row.get(key) is None or row.get(key) != context.get(key) for key in CONTEXT_FIELDS):
            raise ValueError(f"Contexto no conciliado: {row['event_id']}")
        if (row.get("source") != "ESPN_BOXSCORE" or row.get("team_id") != "5" or
            row.get("espn_player_id") != PILOT_PLAYER or row.get("season_end") != PILOT_SEASON or
            row.get("season_type") != PILOT_TYPE or type(row.get("dd")) is not int or row["dd"] not in (0, 1)):
            raise ValueError(f"Registro fuera de alcance: {row['event_id']}")
    corrections = reviewed_lebron_corrections(records) if reviewed else []
    actual_dd = sum(row["dd"] for row in records) + sum(c["corrected_dd"] - c["original_dd"] for c in corrections)
    if actual_dd != PILOT_EXPECTED_DD:
        raise ValueError(f"DD no conciliados: {actual_dd} != {PILOT_EXPECTED_DD}; referencia={PILOT_DD_REFERENCE}")
    return {**bundle, "corrections": corrections}


def create_pilot_database(directory, destination, inventory, snapshot_date, reviewed=False):
    """Construye en temporal y publica únicamente una nueva base íntegra.

    Conserva todo el inventario activo, pero solo importa la temporada piloto.
    No reemplaza ninguna base existente ni escribe en data/dd_records.json.
    """
    bundle = verify_pilot_bundle(directory, reviewed=reviewed)
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(f"No se reemplaza la base existente: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as working:
        temporary = Path(working) / "history.sqlite"
        db = connect_history(temporary)
        try:
            save_inventory(db, snapshot_date, inventory)
            result = store_season(db, PILOT_PLAYER, PILOT_SEASON, PILOT_TYPE, bundle["cutoff"],
                                  bundle["records"], PILOT_EXPECTED, PILOT_REFERENCE)
            if result["status"] != "COUNT_RECONCILED":
                raise ValueError("El conteo no quedó conciliado.")
            save_reviewed_corrections(db, bundle["corrections"])
            stats = query_dd(db, PILOT_PLAYER, [PILOT_SEASON], [PILOT_TYPE], bundle["cutoff"])
            if (stats["games"], stats["dd"]) != (PILOT_EXPECTED, PILOT_EXPECTED_DD):
                raise ValueError("El conteo almacenado no coincide.")
            inventory_count = db.execute("SELECT COUNT(*) FROM active_inventory").fetchone()[0]
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Base SQLite no íntegra.")
        finally:
            db.close()
        # Publicación sin reemplazar un destino preexistente, incluso si aparece
        # entre la comprobación inicial y esta operación.
        os.link(temporary, destination)
    return {"active_candidates": inventory_count, "games": stats["games"], "dd": stats["dd"],
            "without_dd": stats["without_dd"], "coverage_status": stats["coverage_status"],
            "reviewed_corrections": len(bundle["corrections"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof-dir", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--reviewed-nba-corrections", action="store_true")
    args = parser.parse_args()
    # Comprobar artefactos antes de consultar los 30 rosters.
    verify_pilot_bundle(args.proof_dir, reviewed=args.reviewed_nba_corrections)
    from data.nba_players import build_active_identity_inventory
    inventory = build_active_identity_inventory()
    snapshot_date = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    result = create_pilot_database(args.proof_dir, args.db, inventory, snapshot_date, reviewed=args.reviewed_nba_corrections)
    print("BASE PILOTO (una temporada, no carrera completa):", json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

