
import json
from pathlib import Path
from datetime import date
from collections import Counter, defaultdict


DATA_FILE = Path(__file__).resolve().parent / "dd_records.json"

WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

WEEKDAY_ALIASES = {
    "MONDAY": "Monday",
    "TUESDAY": "Tuesday",
    "WEDNESDAY": "Wednesday",
    "THURSDAY": "Thursday",
    "FRIDAY": "Friday",
    "SATURDAY": "Saturday",
    "SUNDAY": "Sunday",
}


class DDStoreError(Exception):
    pass


def parse_game_date(value):
    """Convierte una fecha ISO en date."""
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def get_weekday(game_date):
    """Obtiene el día de la semana en inglés."""
    parsed = parse_game_date(game_date)

    if parsed is None:
        return None

    return WEEKDAYS[parsed.weekday()]


def normalize_weekday(value):
    """Normaliza un día de la semana."""
    if value is None:
        return None

    return WEEKDAY_ALIASES.get(
        str(value).strip().upper()
    )


def load_records():
    """Carga el historial histórico de Double Doubles."""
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
        raise DDStoreError(
            "El historial debe ser una lista."
        )

    return records


def save_records(records):
    """Guarda el historial de forma segura."""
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
    """Valida un registro histórico de Double Double."""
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
        field
        for field in required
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

    if parse_game_date(record["game_date"]) is None:
        raise DDStoreError(
            f"Fecha inválida: {record['game_date']}"
        )

    if record["location"] not in ("HOME", "AWAY"):
        raise DDStoreError("Ubicación inválida.")

    categories = record["dd_categories"]

    if (
        not isinstance(categories, list)
        or len(set(categories)) < 2
    ):
        raise DDStoreError(
            "El registro no cumple la condición DD."
        )

    if not isinstance(record["statistics"], dict):
        raise DDStoreError(
            "Las estadísticas deben ser un diccionario."
        )

    return record


def upsert_records(new_records):
    """Inserta o actualiza registros sin duplicar partidos."""
    records = load_records()

    indexed = {
        (
            str(item["game_id"]),
            str(item["player_id"]),
        ): item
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
    """Devuelve todos los DD históricos de un jugador."""
    records = load_records()

    history = [
        record
        for record in records
        if str(record["player_id"]) == str(player_id)
    ]

    return sorted(
        history,
        key=lambda item: item["game_date"],
    )


def count_by_weekday(history):
    """Cuenta los DD registrados para cada día de la semana."""
    counts = {
        weekday: 0
        for weekday in WEEKDAYS
    }

    for record in history:
        weekday = get_weekday(record["game_date"])

        if weekday:
            counts[weekday] += 1

    return counts


def get_weekday_dd_summary(player_id, weekday):
    """
    Calcula el historial DD de un jugador para un día específico.

    Ejemplo:
    45 DD en Monday -> próximo hito: 46.
    """
    normalized_weekday = normalize_weekday(weekday)

    if normalized_weekday is None:
        raise DDStoreError(
            f"Día de la semana inválido: {weekday}"
        )

    history = get_player_history(player_id)

    matching = [
        record
        for record in history
        if get_weekday(record["game_date"]) == normalized_weekday
    ]

    total = len(matching)

    return {
        "player_id": str(player_id),
        "weekday": normalized_weekday,
        "weekday_dd": total,
        "next_weekday_dd_milestone": total + 1,
        "last_weekday_dd_date": (
            matching[-1]["game_date"]
            if matching else None
        ),
        "history": matching,
    }


def get_player_summary(player_id):
    """
    Genera el resumen histórico DD del jugador.

    Incluye:
    - DD de carrera.
    - DD local y visitante.
    - DD por día de la semana.
    - Próximo hito por cada día.
    - DD por equipo.
    - DD por rival.
    - DD por temporada.
    - DD por categorías.
    """
    history = get_player_history(player_id)

    weekday_counts = count_by_weekday(history)

    home_dd = sum(
        item["location"] == "HOME"
        for item in history
    )

    away_dd = sum(
        item["location"] == "AWAY"
        for item in history
    )

    team_counts = Counter(
        item["team"]
        for item in history
    )

    opponent_counts = Counter(
        item["opponent"]
        for item in history
    )

    season_counts = Counter()

    category_counts = Counter()

    month_counts = Counter()

    for item in history:
        parsed_date = parse_game_date(item["game_date"])

        if parsed_date:
            season = (
                parsed_date.year
                if parsed_date.month >= 10
                else parsed_date.year - 1
            )

            season_counts[f"{season}-{str(season + 1)[-2:]}"] += 1

            month_counts[parsed_date.strftime("%B")] += 1

        for category in item.get("dd_categories", []):
            category_counts[category] += 1

    last_dd = history[-1] if history else None

    return {
        "player_id": str(player_id),

        "player_name": (
            last_dd["player_name"]
            if last_dd else None
        ),

        "career_dd": len(history),

        "next_career_dd_milestone": len(history) + 1,

        "home_dd": home_dd,

        "next_home_dd_milestone": home_dd + 1,

        "away_dd": away_dd,

        "next_away_dd_milestone": away_dd + 1,

        "dd_by_weekday": weekday_counts,

        "next_dd_by_weekday": {
            weekday: count + 1
            for weekday, count in weekday_counts.items()
        },

        "dd_by_team": dict(team_counts),

        "dd_by_opponent": dict(opponent_counts),

        "dd_by_season": dict(season_counts),

        "dd_by_month": dict(month_counts),

        "dd_by_category": dict(category_counts),

        "last_dd_date": (
            last_dd["game_date"]
            if last_dd else None
        ),

        "last_dd_weekday": (
            get_weekday(last_dd["game_date"])
            if last_dd else None
        ),

        "games": history,
    }


def get_player_dd_milestones(player_id, next_opponent=None,
                             next_game_location=None,
                             next_game_weekday=None):
    """
    Calcula los próximos hitos DD según el contexto del partido.

    No estima probabilidades. Devuelve contadores históricos
    y el siguiente número que alcanzaría el jugador.
    """
    summary = get_player_summary(player_id)

    history = summary["games"]

    result = {
        "player_id": str(player_id),

        "career_dd": summary["career_dd"],

        "next_career_dd": (
            summary["next_career_dd_milestone"]
        ),

        "home_dd": summary["home_dd"],

        "next_home_dd": (
            summary["next_home_dd_milestone"]
        ),

        "away_dd": summary["away_dd"],

        "next_away_dd": (
            summary["next_away_dd_milestone"]
        ),

        "next_game_weekday": None,

        "weekday_dd": None,

        "next_weekday_dd": None,

        "opponent_dd": None,

        "next_opponent_dd": None,

        "location_dd": None,

        "next_location_dd": None,
    }

    if next_game_weekday:
        weekday_data = get_weekday_dd_summary(
            player_id,
            next_game_weekday,
        )

        result["next_game_weekday"] = (
            weekday_data["weekday"]
        )

        result["weekday_dd"] = (
            weekday_data["weekday_dd"]
        )

        result["next_weekday_dd"] = (
            weekday_data["next_weekday_dd_milestone"]
        )

    if next_opponent:
        opponent_history = [
            item
            for item in history
            if str(item["opponent"]).casefold()
            == str(next_opponent).casefold()
        ]

        result["opponent_dd"] = len(opponent_history)

        result["next_opponent_dd"] = (
            len(opponent_history) + 1
        )

    if next_game_location:
        location = str(next_game_location).upper()

        if location not in ("HOME", "AWAY"):
            raise DDStoreError(
                "La ubicación del próximo partido debe ser HOME o AWAY."
            )

        location_history = [
            item
            for item in history
            if item["location"] == location
        ]

        result["location_dd"] = len(location_history)

        result["next_location_dd"] = (
            len(location_history) + 1
        )

    return result
