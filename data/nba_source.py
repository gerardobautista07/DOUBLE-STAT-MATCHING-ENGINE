from datetime import date

from data.validation import validate_player_record


class NBADataSourceError(Exception):
    pass


def validate_nba_response(record: dict) -> dict:
    """
    Valida un registro recibido de una fuente NBA.
    No genera ni completa estadísticas faltantes.
    """
    try:
        validated = validate_player_record(record)
    except (ValueError, TypeError) as error:
        raise NBADataSourceError(
            f"Registro NBA rechazado: {error}"
        ) from error

    if validated["as_of_date"] != date.today().isoformat():
        raise NBADataSourceError(
            "La fecha de referencia no corresponde a hoy."
        )

    return validated


def load_nba_record(record: dict) -> dict:
    """
    Punto de entrada para registros obtenidos de una fuente externa.
    """
    if not isinstance(record, dict):
        raise NBADataSourceError(
            "La respuesta de la fuente debe ser un objeto."
        )

    return validate_nba_response(record)
