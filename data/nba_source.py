from datetime import date, datetime
import time

from data.validation import validate_player_record
from nba_api.stats.endpoints import playergamelogs


class NBADataSourceError(Exception):
    pass


def season_start_year(value: date) -> int:
    return value.year if value.month >= 10 else value.year - 1


def season_label(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def parse_game_date(value) -> date:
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
            f"Error consultando NBA Stats: {season}: {error}"
        ) from error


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

    first_year = season_start_year(debut)
    last_year = season_start_year(reference)

    all_games = []

    for year in range(first_year, last_year + 1):
        season = season_label(year)

        logs = fetch_season_logs(
            player_id,
            season,
            season_type,
        )

        if logs.empty:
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

            matchup = str(row["MATCHUP"])

            try:
                dd_value = int(row["DD2"])
            except (TypeError, ValueError, OverflowError):
                raise NBADataSourceError(
                    f"Valor DD2 inválido en el partido {row['GAME_ID']}."
                )

            if dd_value not in (0, 1):
                raise NBADataSourceError(
                    f"Valor DD2 inesperado: {dd_value}"
                )

            if " vs. " in matchup:
                location = "HOME"
                opponent = matchup.split(" vs. ")[-1].strip()

            elif " @ " in matchup:
                location = "AWAY"
                opponent = matchup.split(" @ ")[-1].strip()

            else:
                raise NBADataSourceError(
                    f"Formato MATCHUP desconocido: {matchup}"
                )

            all_games.append({
                "game_id": str(row["GAME_ID"]),
                "game_date": game_date.isoformat(),
                "season": season,
                "dd": dd_value,
                "location": location,
                "opponent": opponent,
            })

        time.sleep(0.6)

    if not all_games:
        raise NBADataSourceError(
            "NBA Stats no devolvió partidos para el jugador."
        )

    game_ids = [game["game_id"] for game in all_games]

    if len(game_ids) != len(set(game_ids)):
        raise NBADataSourceError(
            "Se detectaron partidos duplicados."
        )

    
    all_games.sort(
        key=lambda game: (game["game_date"], game["game_id"])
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

    opponent_games = []
    opponent_dd_games = []

    if next_opponent:
        opponent_code = next_opponent.strip().upper()

        opponent_games = [
            game for game in all_games
            if game["opponent"].upper() == opponent_code
        ]

        opponent_dd_games = [
            game for game in dd_games
            if game["opponent"].upper() == opponent_code
        ]

    last_dd = max(
        (game["game_date"] for game in dd_games),
        default=None,
    )

    return {
        "player_id": int(player_id),
        "as_of_date": reference.isoformat(),
        "season_type": season_type,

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

        "last_dd_date": last_dd,
        "games_checked": len(all_games),
        "game_history": all_games,
        "dd_history": dd_games,

        "next_opponent": next_opponent,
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
        expected_as_of_date
    )
