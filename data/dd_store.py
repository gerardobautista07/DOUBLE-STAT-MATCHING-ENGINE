import json
from pathlib import Path


DATA_FILE = Path(__file__).resolve().parent / "dd_records.json"


class DDStoreError(Exception):
    pass


def load_records():
    if not DATA_FILE.exists():
        return []

    try:
        with DATA_FILE.open("r", encoding="utf-8") as file:
            records = json.load(file)
    except (json.JSONDecodeError, OSError) as error:
        raise DDStoreError(
            f"No se pudo leer el historial: {error}"
        ) from error

    if not isinstance(records, list):
        raise DDStoreError("El historial debe ser una lista.")

    return records


def save_records(records):
    temporary_file = DATA_FILE.with_suffix(".tmp")

    try:
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(
                records,
                file,
                ensure_ascii=False,
                indent=2,
            )

        temporary_file.replace(DATA_FILE)

    except OSError as error:
        raise DDStoreError(
            f"No se pudo guardar el historial: {error}"
        ) from error


def validate_dd_record(record):
    required = [
        "game_id",
        "game_date",
        "player_id",
        "player_name",
        "team",
        "opponent",
        "location",
        "dd_categories",
        "statistics",
    ]

    if not isinstance(record, dict):
        raise DDStoreError("Registro inválido.")

    missing = [
        field for field in required
        if field not in record
    ]

    if missing:
        raise DDStoreError(
            f"Faltan campos: {', '.join(missing)}"
        )

    if not str(record["game_id"]).strip():
        raise DDStoreError("GAME_ID vacío.")

    if not str(record["player_id"]).strip():
        raise DDStoreError("PLAYER_ID vacío.")

    if record["location"] not in ("HOME", "AWAY"):
        raise DDStoreError("Ubicación inválida.")

    categories = record["dd_categories"]

    if not isinstance(categories, list) or len(set(categories)) < 2:
        raise DDStoreError("El registro no cumple la condición DD.")

    return record


def upsert_records(new_records):
    records = load_records()

    indexed = {
        (str(item["game_id"]), str(item["player_id"])): item
        for item in records
    }

    inserted = 0
    updated = 0

    for raw_record in new_records:
        record = validate_dd_record(raw_record)

        key = (
            str(record["game_id"]),
            str(record["player_id"]),
        )

        if key in indexed:
            indexed[key] = record
            updated += 1
        else:
            indexed[key] = record
            inserted += 1

    result = list(indexed.values())

    result.sort(
        key=lambda item: (
            item["game_date"],
            str(item["player_id"]),
        )
    )

    save_records(result)

    return {
        "total_records": len(result),
        "inserted": inserted,
        "updated": updated,
    }


def get_player_history(player_id):
    records = load_records()

    return [
        record for record in records
        if str(record["player_id"]) == str(player_id)
    ]


def get_player_summary(player_id):
    history = get_player_history(player_id)

    return {
        "player_id": str(player_id),
        "player_name": (
            history[-1]["player_name"] if history else None
        ),
        "career_dd": len(history),
        "home_dd": sum(
            item["location"] == "HOME"
            for item in history
        ),
        "away_dd": sum(
            item["location"] == "AWAY"
            for item in history
        ),
        "last_dd_date": (
            max(item["game_date"] for item in history)
            if history else None
        ),
        "games": history,
    }
