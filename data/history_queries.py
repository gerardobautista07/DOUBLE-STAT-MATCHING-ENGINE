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
                """SELECT COUNT(*) FROM effective_player_games WHERE espn_player_id=? AND season_end=?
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



def historical_input(db, candidate_key, snapshot):
    """Contexto DD observado al cierre anterior. No confundirlo con una carrera certificada."""
    import json

    row = db.execute(
        "SELECT * FROM dd_snapshot WHERE snapshot=? AND candidate_key=?",
        (iso_date(snapshot), candidate_key),
    ).fetchone()
    if not row or row["cutoff"] >= snapshot:
        raise HistoryCoverageError("Sin corte previo")
    p = json.loads(row["context"])
    teams = dict(db.execute("SELECT id,code FROM dd_team"))
    pid = p["espn_player_id"]
    games = []
    # Older databases can still expose historical DD without a sports import.
    labels = {}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='view' AND name='sports_dd'").fetchone():
        labels = dict(db.execute("""SELECT event_id,dd FROM sports_dd
            WHERE espn_player_id=? AND game_date<=?""",(pid,row["cutoff"])))
    for g in db.execute(
        """SELECT g.*,v.name arena FROM effective_player_games g
            LEFT JOIN official_review a USING(espn_player_id,event_id)
            LEFT JOIN arena_fixture f ON f.day=g.game_date
                AND f.home=CASE WHEN g.location='HOME' THEN g.team_id ELSE g.opponent_id END
                AND f.away=CASE WHEN g.location='HOME' THEN g.opponent_id ELSE g.team_id END
            LEFT JOIN game_arena v ON v.gid=COALESCE(a.gid,f.gid) AND v.day=g.game_date
            WHERE g.espn_player_id=? AND g.game_date<=? ORDER BY g.game_date,g.event_id""",
        (pid, row["cutoff"]),
    ):
        y = g["season_end"]
        games.append(
            dict(
                game_id=g["event_id"],arena=g["arena"],
                game_date=g["game_date"],
                season=f"{y-1}-{y%100:02}",
                season_type=(
                    "Regular Season" if g["season_type"] == "REGULAR" else "Playoffs"
                ),
                team=teams[g["team_id"]],
                opponent=teams[g["opponent_id"]],
                location=g["location"],
                dd=g["dd"],sports_dd=labels.get(g["event_id"]),
            )
        )
    if row["status"] in ("COUNT_RECONCILED", "CERTIFIED"):
        checks = db.execute(
            """SELECT season_end,season_type,observed_games,status FROM season_coverage
                         WHERE espn_player_id=? AND cutoff=?""",
            (pid, row["cutoff"]),
        ).fetchall()
        from collections import Counter

        seen = Counter(
            (
                int(g["season"][:4]) + 1,
                "REGULAR" if g["season_type"] == "Regular Season" else "PLAYOFFS",
            )
            for g in games
        )
        if (
            not checks
            or any(r["status"] != "COUNT_RECONCILED" for r in checks)
            or seen != Counter({(r[0], r[1]): r[2] for r in checks})
        ):
            raise HistoryCoverageError("Cobertura modificada desde la revisión")
    fixture = p["next_game"]
    if fixture and fixture["game_date"] < snapshot:
        raise HistoryCoverageError("Partido anterior al corte")
    if fixture:
        y = fixture["season_end"]
        p.update(
            opponent=teams[fixture["opponent_id"]],
            arena=fixture.get("arena"),
            location=fixture["location"],
            season=f"{y-1}-{y%100:02}",
            season_type=(
                "Regular Season" if fixture["season_type"] == "REGULAR" else "Playoffs"
            ),
        )
    return dict(
        p,
        player_name=p["full_name"],
        game_history=games,
        debut_date=row["debut"],
        coverage=row["status"],
        cutoff=row["cutoff"],
        audit=json.loads(row["audit"]),
    )
