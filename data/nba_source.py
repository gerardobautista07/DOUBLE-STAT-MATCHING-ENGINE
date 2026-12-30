from datetime import date, datetime
from collections import Counter
import time

from data.validation import validate_player_record
from nba_api.stats.endpoints import playergamelogs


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

    for fmt in ("%b %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass

    raise NBADataSourceError(
        f"Fecha de partido inválida: {value}"
    )


def fetch_season_logs(player_id, season, season_type):
    try:
        response = playergamelogs.PlayerGameLogs(
            player_id_nullable=str(player_id),
            season_nullable=season,
            season_type_nullable=season_type,
            timeout=60,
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
    return dict(Counter(
        game[field]
        for game in history
        if game.get(field) is not None
    ))


def _count_dd_by(history, field):
    return _count_games_by(
        [game for game in history if game["dd"] == 1],
        field,
    )


def fetch_player_dd_data(
    player_id: int,
    debut_date: str,
    as_of_date: str,
    next_opponent: str = None,
    season_type: str = "Regular Season",
) -> dict:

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
                time.sleep(0.6)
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
                game_date = parse_game_date(row["GAME_DATE"])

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
                    "weekday": WEEKDAYS[game_date.weekday()],
                    "day_of_year": game_date.timetuple().tm_yday,
                    "season": season,
                    "season_type": competition,
                    "team": team,
                    "opponent": opponent,
                    "location": location,
                    "dd": dd_value,
                })

            time.sleep(0.6)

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
        game for game in all_games
        if game["dd"] == 1
    ]

    current_season = season_label(last_year)

    season_games = [
        game for game in all_games
        if game["season"] == current_season
    ]

    season_dd_games = [
        game for game in dd_games
        if game["season"] == current_season
    ]

    opponent_code = (
        next_opponent.strip().upper()
        if next_opponent else None
    )

    opponent_games = [
        game for game in all_games
        if opponent_code
        and game["opponent"] == opponent_code
    ]

    opponent_dd_games = [
        game for game in dd_games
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
        game["weekday"] for game in all_games
    )

    dd_by_weekday = Counter(
        game["weekday"] for game in dd_games
    )

    games_by_season_type = Counter(
        game["season_type"] for game in all_games
    )

    dd_by_season_type = Counter(
        game["season_type"] for game in dd_games
    )

    games_by_season = Counter(
        game["season"] for game in all_games
    )

    dd_by_season = Counter(
        game["season"] for game in dd_games
    )

    games_by_month = Counter(
        parse_game_date(game["game_date"]).strftime("%B")
        for game in all_games
    )

    dd_by_month = Counter(
        parse_game_date(game["game_date"]).strftime("%B")
        for game in dd_games
    )

    games_by_team = Counter(
        game["team"] for game in all_games
    )

    dd_by_team = Counter(
        game["team"] for game in dd_games
    )

    games_by_opponent = Counter(
        game["opponent"] for game in all_games
    )

    dd_by_opponent = Counter(
        game["opponent"] for game in dd_games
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

        "games_by_season_type": dict(games_by_season_type),
        "dd_by_season_type": dict(dd_by_season_type),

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
                "La fecha no coincide con la solicitada."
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

    return validate_nba_response(
        record,
        expected_as_of_date,
    )
