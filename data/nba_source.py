
from datetime import date, datetime
from collections import Counter
import time

from data.validation import validate_player_record
from nba_api.stats.endpoints import (
    playergamelogs,
    commonplayerinfo,
)


class NBADataSourceError(Exception):
    pass


WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

SEASON_TYPES = (
    "Regular Season",
    "Playoffs",
)

REQUEST_TIMEOUT = 60
REQUEST_DELAY = 0.6


def season_start_year(value: date) -> int:
    return value.year if value.month >= 10 else value.year - 1


def season_label(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def parse_game_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    text = str(value).strip()

    formats = (
        "%b %d, %Y",
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
    )

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass

    raise NBADataSourceError(
        f"Fecha inválida: {value}"
    )


def fetch_player_bio(player_id: int) -> dict:
    """
    Obtiene la identidad y los datos biográficos oficiales
    mediante CommonPlayerInfo de NBA Stats.
    """
    try:
        response = commonplayerinfo.CommonPlayerInfo(
            player_id=int(player_id),
            timeout=REQUEST_TIMEOUT,
        )

        frame = response.common_player_info.get_data_frame()

    except Exception as error:
        raise NBADataSourceError(
            f"No se pudo consultar la ficha biográfica "
            f"del jugador {player_id}: {error}"
        ) from error

    if frame.empty:
        raise NBADataSourceError(
            f"NBA Stats no devolvió ficha para "
            f"el jugador {player_id}."
        )

    row = frame.iloc[0]

    required = {
        "PERSON_ID",
        "DISPLAY_FIRST_LAST",
        "BIRTHDATE",
        "FROM_YEAR",
    }

    missing = required - set(frame.columns)

    if missing:
        raise NBADataSourceError(
            f"Faltan campos biográficos NBA: {sorted(missing)}"
        )

    try:
        official_id = int(row["PERSON_ID"])

        if official_id != int(player_id):
            raise NBADataSourceError(
                "El ID de la ficha no coincide con "
                "el ID solicitado."
            )

        birth_date = parse_game_date(row["BIRTHDATE"])

        first_season_year = int(row["FROM_YEAR"])

        if first_season_year <= 0:
            raise ValueError("FROM_YEAR inválido")

        player_name = str(
            row["DISPLAY_FIRST_LAST"]
        ).strip()

        if not player_name:
            raise ValueError("Nombre vacío")

    except (TypeError, ValueError, OverflowError) as error:
        raise NBADataSourceError(
            f"Ficha biográfica incompleta o inválida "
            f"para el jugador {player_id}: {error}"
        ) from error

    return {
        "player_id": official_id,
        "player_name": player_name,
        "full_name": player_name,
        "birth_date": birth_date.isoformat(),
        "first_season_year": first_season_year,
        "bio_source": "NBA Stats CommonPlayerInfo",
    }


def fetch_season_logs(player_id, season, season_type):
    try:
        response = playergamelogs.PlayerGameLogs(
            player_id_nullable=str(player_id),
            season_nullable=season,
            season_type_nullable=season_type,
            timeout=REQUEST_TIMEOUT,
        )

        return response.player_game_logs.get_data_frame()

    except Exception as error:
        raise NBADataSourceError(
            f"Error consultando NBA Stats: {season}, "
            f"{season_type}: {error}"
        ) from error


def normalize_season_types(season_type):
    if isinstance(season_type, (list, tuple, set)):
        requested = list(season_type)

    elif str(season_type).strip().casefold() in (
        "both",
        "all",
        "regular season + playoffs",
    ):
        requested = list(SEASON_TYPES)

    else:
        requested = [str(season_type).strip()]

    normalized = []

    for value in requested:
        if value not in SEASON_TYPES:
            raise NBADataSourceError(
                f"Tipo de temporada no admitido: {value}"
            )

        if value not in normalized:
            normalized.append(value)

    if not normalized:
        raise NBADataSourceError(
            "Debe solicitarse al menos un tipo de temporada."
        )

    return normalized


def parse_matchup(matchup):
    text = str(matchup).strip()

    if " vs. " in text:
        team, opponent = text.split(" vs. ", 1)
        location = "HOME"

    elif " @ " in text:
        team, opponent = text.split(" @ ", 1)
        location = "AWAY"

    else:
        raise NBADataSourceError(
            f"Formato MATCHUP desconocido: {matchup}"
        )

    return (
        team.strip().upper(),
        opponent.strip().upper(),
        location,
    )


def _count_games_by(history, field):
    return dict(
        Counter(
            game[field]
            for game in history
            if game.get(field) is not None
        )
    )


def _count_dd_by(history, field):
    return _count_games_by(
        [
            game
            for game in history
            if game["dd"] == 1
        ],
        field,
    )


def fetch_player_dd_data(
    player_id: int,
    debut_date: str,
    as_of_date: str,
    next_opponent: str = None,
    season_type: str = "Regular Season",
) -> dict:
    """
    Recupera el historial de partidos desde la fecha indicada.

    Conserva el historial completo de partidos y separa
    los partidos que terminaron en Double Double.
    """
    try:
        debut = date.fromisoformat(debut_date)
        reference = date.fromisoformat(as_of_date)

    except (TypeError, ValueError) as error:
        raise NBADataSourceError(
            "Las fechas deben tener formato YYYY-MM-DD."
        ) from error

    if debut > reference:
        raise NBADataSourceError(
            "El debut es posterior a la fecha de consulta."
        )

    requested_types = normalize_season_types(season_type)

    first_year = season_start_year(debut)
    last_year = season_start_year(reference)

    all_games = []

    for year in range(first_year, last_year + 1):
        season = season_label(year)

        for competition in requested_types:
            logs = fetch_season_logs(
                player_id,
                season,
                competition,
            )

            if logs.empty:
                time.sleep(REQUEST_DELAY)
                continue

            required = {
                "GAME_ID",
                "GAME_DATE",
                "MATCHUP",
                "DD2",
            }

            missing = required - set(logs.columns)

            if missing:
                raise NBADataSourceError(
                    f"Faltan columnas NBA: {sorted(missing)}"
                )

            for _, row in logs.iterrows():
                game_date = parse_game_date(
                    row["GAME_DATE"]
                )

                if game_date < debut or game_date > reference:
                    continue

                try:
                    dd_value = int(row["DD2"])

                except (TypeError, ValueError, OverflowError):
                    raise NBADataSourceError(
                        f"Valor DD2 inválido en el partido "
                        f"{row['GAME_ID']}."
                    )

                if dd_value not in (0, 1):
                    raise NBADataSourceError(
                        f"Valor DD2 inesperado: {dd_value}"
                    )

                team, opponent, location = parse_matchup(
                    row["MATCHUP"]
                )

                all_games.append({
                    "game_id": str(row["GAME_ID"]),
                    "game_date": game_date.isoformat(),
                    "weekday": WEEKDAYS[
                        game_date.weekday()
                    ],
                    "day_of_year": (
                        game_date.timetuple().tm_yday
                    ),
                    "season": season,
                    "season_type": competition,
                    "team": team,
                    "opponent": opponent,
                    "location": location,
                    "dd": dd_value,
                })

            time.sleep(REQUEST_DELAY)

    if not all_games:
        raise NBADataSourceError(
            "NBA Stats no devolvió partidos para el jugador."
        )

    game_keys = [
        (game["game_id"], game["season_type"])
        for game in all_games
    ]

    if len(game_keys) != len(set(game_keys)):
        raise NBADataSourceError(
            "Se detectaron partidos duplicados."
        )

    all_games.sort(
        key=lambda game: (
            game["game_date"],
            game["game_id"],
            game["season_type"],
        )
    )

    dd_games = [
        game
        for game in all_games
        if game["dd"] == 1
    ]

    current_season = season_label(last_year)

    season_games = [
        game
        for game in all_games
        if game["season"] == current_season
    ]

    season_dd_games = [
        game
        for game in dd_games
        if game["season"] == current_season
    ]

    opponent_code = (
        next_opponent.strip().upper()
        if next_opponent else None
    )

    opponent_games = [
        game
        for game in all_games
        if opponent_code
        and game["opponent"] == opponent_code
    ]

    opponent_dd_games = [
        game
        for game in dd_games
        if opponent_code
        and game["opponent"] == opponent_code
    ]

    last_dd = (
        dd_games[-1]["game_date"]
        if dd_games else None
    )

    first_dd = (
        dd_games[0]["game_date"]
        if dd_games else None
    )

    games_by_weekday = Counter(
        game["weekday"]
        for game in all_games
    )

    dd_by_weekday = Counter(
        game["weekday"]
        for game in dd_games
    )

    games_by_season_type = Counter(
        game["season_type"]
        for game in all_games
    )

    dd_by_season_type = Counter(
        game["season_type"]
        for game in dd_games
    )

    games_by_season = Counter(
        game["season"]
        for game in all_games
    )

    dd_by_season = Counter(
        game["season"]
        for game in dd_games
    )

    games_by_month = Counter(
        parse_game_date(
            game["game_date"]
        ).strftime("%B")
        for game in all_games
    )

    dd_by_month = Counter(
        parse_game_date(
            game["game_date"]
        ).strftime("%B")
        for game in dd_games
    )

    games_by_team = Counter(
        game["team"]
        for game in all_games
    )

    dd_by_team = Counter(
        game["team"]
        for game in dd_games
    )

    games_by_opponent = Counter(
        game["opponent"]
        for game in all_games
    )

    dd_by_opponent = Counter(
        game["opponent"]
        for game in dd_games
    )

    return {
        "player_id": int(player_id),
        "as_of_date": reference.isoformat(),
        "debut_date": debut.isoformat(),

        "season_type": (
            requested_types[0]
            if len(requested_types) == 1
            else "Both"
        ),

        "season_types_included": requested_types,
        "current_season": current_season,

        "career_games": len(all_games),
        "career_dd": len(dd_games),

        "regular_season_games": (
            games_by_season_type.get(
                "Regular Season", 0
            )
        ),

        "playoff_games": (
            games_by_season_type.get(
                "Playoffs", 0
            )
        ),

        "season_games": len(season_games),
        "season_dd": len(season_dd_games),

        "home_games": sum(
            game["location"] == "HOME"
            for game in all_games
        ),

        "away_games": sum(
            game["location"] == "AWAY"
            for game in all_games
        ),

        "home_dd": sum(
            game["location"] == "HOME"
            for game in dd_games
        ),

        "away_dd": sum(
            game["location"] == "AWAY"
            for game in dd_games
        ),

        "opponent_games": len(opponent_games),
        "opponent_dd": len(opponent_dd_games),

        "games_by_weekday": dict(games_by_weekday),
        "dd_by_weekday": dict(dd_by_weekday),

        "games_by_season_type": dict(
            games_by_season_type
        ),

        "dd_by_season_type": dict(
            dd_by_season_type
        ),

        "games_by_season": dict(games_by_season),
        "dd_by_season": dict(dd_by_season),

        "games_by_month": dict(games_by_month),
        "dd_by_month": dict(dd_by_month),

        "games_by_team": dict(games_by_team),
        "dd_by_team": dict(dd_by_team),

        "games_by_opponent": dict(games_by_opponent),
        "dd_by_opponent": dict(dd_by_opponent),

        "last_dd_date": last_dd,
        "first_dd_date": first_dd,

        "games_checked": len(all_games),
        "game_history": all_games,
        "dd_history": dd_games,

        "next_opponent": opponent_code,
        "source": "NBA Stats",
    }


def fetch_player_complete_data(
    player_id: int,
    as_of_date: str,
    next_opponent: str = None,
    season_type: str = "Both",
) -> dict:
    """
    Construye un registro completo:

    1. Identidad y nacimiento desde CommonPlayerInfo.
    2. Primera temporada registrada desde FROM_YEAR.
    3. Historial completo desde esa temporada.
    4. Debut derivado del primer partido recuperado.

    El debut resultante corresponde al primer partido
    de temporada regular/playoffs recuperado, no a preseason.
    """
    try:
        reference = date.fromisoformat(as_of_date)

    except (TypeError, ValueError) as error:
        raise NBADataSourceError(
            "as_of_date debe tener formato YYYY-MM-DD."
        ) from error

    bio = fetch_player_bio(player_id)

    first_season_year = bio["first_season_year"]

    # Octubre inicia la temporada indicada por FROM_YEAR.
    search_start = date(first_season_year, 10, 1)

    if search_start > reference:
        raise NBADataSourceError(
            "La primera temporada registrada es posterior "
            "a la fecha de consulta."
        )

    history = fetch_player_dd_data(
        player_id=int(player_id),
        debut_date=search_start.isoformat(),
        as_of_date=reference.isoformat(),
        next_opponent=next_opponent,
        season_type=season_type,
    )

    games = history["game_history"]

    if not games:
        raise NBADataSourceError(
            "No se pudo verificar el debut del jugador."
        )

    verified_debut = min(
        game["game_date"]
        for game in games
    )

    complete_record = {
        **bio,
        **history,
        "debut_date": verified_debut,
        "player_name": bio["player_name"],
        "full_name": bio["full_name"],
        "birth_date": bio["birth_date"],
        "debut_source": (
            "NBA Stats PlayerGameLogs: "
            "primer partido recuperado"
        ),
    }

    return complete_record


def validate_nba_response(
    record: dict,
    expected_as_of_date: str = None,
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
                "La fecha no coincide con la solicitada."
            )

    return validated


def load_nba_record(
    record: dict,
    expected_as_of_date: str = None,
) -> dict:

    if not isinstance(record, dict):
        raise NBADataSourceError(
            "La respuesta debe ser un objeto."
        )

    return validate_nba_response(
        record,
        expected_as_of_date,
    )
