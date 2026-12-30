from datetime import date
from typing import Any


REQUIRED_FIELDS = [
    "player_id",
    "player_name",
    "as_of_date",
    "career_dd",
    "season_dd",
    "home_dd",
    "away_dd",
    "opponent_dd",
    "last_dd_date",
    "birth_date",
    "debut_date",
]

OPTIONAL_STAT_FIELDS = [
    "career_games",
    "season_games",
    "home_games",
    "away_games",
    "opponent_games",
    "playoff_games",
    "regular_season_games",
]


def parse_date(value: Any, field: str) -> date:
    if not isinstance(value, str):
        raise ValueError(
            f"{field}: debe ser una fecha YYYY-MM-DD"
        )

    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(
            f"{field}: fecha inválida: {value}"
        )


def validate_nonnegative_integer(record, field):
    if field not in record:
        return

    value = record[field]

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            f"{field} debe ser un número entero"
        )

    if value < 0:
        raise ValueError(
            f"{field} no puede ser negativo"
        )


def validate_player_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise ValueError(
            "El registro debe ser un diccionario"
        )

    missing = [
        field for field in REQUIRED_FIELDS
        if field not in record
    ]

    if missing:
        raise ValueError(
            f"Faltan campos: {', '.join(missing)}"
        )

    if not str(record["player_id"]).strip():
        raise ValueError(
            "player_id no puede estar vacío"
        )

    if not str(record["player_name"]).strip():
        raise ValueError(
            "player_name no puede estar vacío"
        )

    as_of = parse_date(
        record["as_of_date"],
        "as_of_date",
    )

    birth = parse_date(
        record["birth_date"],
        "birth_date",
    )

    debut = parse_date(
        record["debut_date"],
        "debut_date",
    )

    if birth > as_of:
        raise ValueError(
            "La fecha de nacimiento está en el futuro"
        )

    if debut > as_of:
        raise ValueError(
            "La fecha de debut está en el futuro"
        )

    if debut < birth:
        raise ValueError(
            "El debut no puede ser anterior al nacimiento"
        )

    dd_fields = [
        "career_dd",
        "season_dd",
        "home_dd",
        "away_dd",
        "opponent_dd",
    ]

    for field in dd_fields:
        validate_nonnegative_integer(record, field)

    for field in OPTIONAL_STAT_FIELDS:
        validate_nonnegative_integer(record, field)

    if record["season_dd"] > record["career_dd"]:
        raise ValueError(
            "Los DD de temporada superan los DD de carrera"
        )

    if (
        record["home_dd"] + record["away_dd"]
        > record["career_dd"]
    ):
        raise ValueError(
            "Los DD de local y visitante superan los DD de carrera"
        )

    if "career_games" in record:
        if record["career_dd"] > record["career_games"]:
            raise ValueError(
                "Los DD de carrera superan los partidos disputados"
            )

    if "season_games" in record:
        if record["season_dd"] > record["season_games"]:
            raise ValueError(
                "Los DD de temporada superan los partidos disputados"
            )

    if "home_games" in record:
        if record["home_dd"] > record["home_games"]:
            raise ValueError(
                "Los DD locales superan los partidos locales"
            )

    if "away_games" in record:
        if record["away_dd"] > record["away_games"]:
            raise ValueError(
                "Los DD visitantes superan los partidos visitantes"
            )

    last_dd = record["last_dd_date"]

    if last_dd is not None:
        last_dd = parse_date(
            last_dd,
            "last_dd_date",
        )

        if last_dd > as_of:
            raise ValueError(
                "El último DD está fechado en el futuro"
            )

        if last_dd < debut:
            raise ValueError(
                "El último DD es anterior al debut"
            )

        if record["career_dd"] == 0:
            raise ValueError(
                "Un jugador sin DD no puede tener fecha de último DD"
            )

    elif record["career_dd"] > 0:
        raise ValueError(
            "Falta la fecha del último DD"
        )

    return {
        **record,
        "as_of_date": as_of.isoformat(),
        "birth_date": birth.isoformat(),
        "debut_date": debut.isoformat(),
        "last_dd_date": (
            last_dd.isoformat() if last_dd else None
        ),
    }
