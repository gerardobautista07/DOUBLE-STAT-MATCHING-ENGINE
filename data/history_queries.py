"""Consultas combinables de DD sobre temporadas explícitamente conciliadas.

No infiere el debut, ni declara una carrera completa, ni genera probabilidades.
COUNT_RECONCILED es reconciliación de conteos; no prueba identidad por sí sola.
"""
from data.history_store import iso_date


WEEKDAYS = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
COMPETITIONS = ("REGULAR", "PLAYOFFS")


class HistoryCoverageError(ValueError):
    pass


def query_dd(connection, espn_player_id, seasons, season_types, cutoff, *,
             team_id=None, opponent_id=None, location=None, weekday=None,
             month=None, start_date=None, end_date=None):
    """Cuenta partidos y DD de la intersección exacta de los filtros.

    seasons y season_types son explícitos. Para combinar playoffs y regular
    se necesita cobertura conciliada de cada par temporada/competición al corte.
    Un cero observado solo se devuelve luego de verificar cobertura.
    """
    if espn_player_id is None or not str(espn_player_id).strip():
        raise ValueError("ID ESPN ausente.")
    athlete = str(espn_player_id)
    cutoff = iso_date(cutoff)
    seasons = tuple(seasons)
    season_types = tuple(season_types)
    if not seasons or len(set(seasons)) != len(seasons) or any(type(s) is not int or s < 2004 for s in seasons):
        raise ValueError("Temporadas inválidas o duplicadas.")
    if not season_types or len(set(season_types)) != len(season_types) or any(s not in COMPETITIONS for s in season_types):
        raise ValueError("Competiciones inválidas o duplicadas.")
    if location is not None and location not in ("HOME", "AWAY"):
        raise ValueError("Localía inválida.")
    if weekday is not None and weekday not in WEEKDAYS:
        raise ValueError("Día semanal inválido.")
    if month is not None and (type(month) is not int or not 1 <= month <= 12):
        raise ValueError("Mes inválido.")
    start_date = iso_date(start_date) if start_date is not None else None
    end_date = iso_date(end_date) if end_date is not None else cutoff
    if end_date > cutoff or (start_date and start_date > end_date):
        raise ValueError("Intervalo inválido o posterior al corte.")

    active = connection.execute(
        """SELECT identity_status FROM active_inventory WHERE espn_player_id=?
           AND snapshot_date=(SELECT MAX(snapshot_date) FROM active_inventory)""", (athlete,)
    ).fetchone()
    if active is None:
        raise HistoryCoverageError("Jugador ausente del inventario activo vigente.")

    coverage = []
    for year in seasons:
        for competition in season_types:
            row = connection.execute(
                """SELECT observed_games, expected_games, status, reference FROM season_coverage
                   WHERE espn_player_id=? AND season_end=? AND season_type=? AND cutoff=?""",
                (athlete, year, competition, cutoff),
            ).fetchone()
            if row is None or row["status"] != "COUNT_RECONCILED":
                raise HistoryCoverageError(f"Cobertura no conciliada: {athlete} {year} {competition} al {cutoff}")
            actual = connection.execute(
                """SELECT COUNT(*) FROM player_games WHERE espn_player_id=? AND season_end=?
                   AND season_type=? AND game_date<=?""", (athlete, year, competition, cutoff)
            ).fetchone()[0]
            if actual != row["observed_games"] or actual != row["expected_games"]:
                raise HistoryCoverageError(f"Conteos persistidos inconsistentes: {year} {competition}")
            coverage.append({"season_end": year, "season_type": competition,
                             "games": actual, "reference": row["reference"]})

    clauses = ["espn_player_id=?", f"season_end IN ({','.join('?' for _ in seasons)})",
               f"season_type IN ({','.join('?' for _ in season_types)})", "game_date<=?"]
    params = [athlete, *seasons, *season_types, end_date]
    if start_date:
        clauses.append("game_date>=?")
        params.append(start_date)
    for field, value in (("team_id", team_id), ("opponent_id", opponent_id), ("location", location)):
        if value is not None:
            if not str(value).strip():
                raise ValueError(f"Filtro vacío: {field}")
            clauses.append(f"{field}=?")
            params.append(str(value))
    if weekday is not None:
        clauses.append("strftime('%w',game_date)=?")
        params.append(str(WEEKDAYS.index(weekday)))
    if month is not None:
        clauses.append("strftime('%m',game_date)=?")
        params.append(f"{month:02d}")

    result = connection.execute(
        """SELECT COUNT(*) AS games, COALESCE(SUM(dd),0) AS dd,
           MAX(game_date) AS last_game_date,
           MAX(CASE WHEN dd=1 THEN game_date END) AS last_dd_date
           FROM effective_player_games WHERE """ + " AND ".join(clauses), params
    ).fetchone()
    games, dd = result["games"], result["dd"]
    return {
        "espn_player_id": athlete, "identity_status": active["identity_status"],
        "cutoff": cutoff, "coverage_status": "COUNT_RECONCILED", "coverage": coverage,
        "scope": {"seasons": list(seasons), "season_types": list(season_types),
                  "team_id": team_id, "opponent_id": opponent_id, "location": location,
                  "weekday": weekday, "month": month, "start_date": start_date, "end_date": end_date},
        "games": games, "dd": dd, "without_dd": games-dd,
        "last_game_date": result["last_game_date"], "last_dd_date": result["last_dd_date"],
        "next_dd_if_matching_context": dd+1,
        "next_game_if_matching_context": games+1,
    }

