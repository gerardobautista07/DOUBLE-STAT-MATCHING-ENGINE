from data.validation import validate_player_record


class NBADataSourceError(Exception):
    pass


def validate_nba_response(
    record: dict,
    expected_as_of_date: str = None
) -> dict:

    try:
        validated = validate_player_record(record)
    except (ValueError, TypeError) as error:
        raise NBADataSourceError(
            f"Registro NBA rechazado: {error}"
        ) from error

    if expected_as_of_date is not None:
        if validated["as_of_date"] != expected_as_of_date:
            raise NBADataSourceError(
                "La fecha del registro no coincide con la fecha solicitada."
            )

    return validated


def load_nba_record(
    record: dict,
    expected_as_of_date: str = None
) -> dict:

    if not isinstance(record, dict):
        raise NBADataSourceError(
            "La respuesta debe ser un objeto."
        )

    return validate_nba_response(record, expected_as_of_date)
