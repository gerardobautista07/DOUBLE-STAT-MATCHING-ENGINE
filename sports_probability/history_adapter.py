"""Read-only adapter for the experimental sports DD baseline."""
from datetime import date
from data.sports_inputs import prepare

from sports_probability.baseline import Game, estimate_dd


def estimate_season(db, *, espn_player_id, season_end, season_type, target_date):
    """Use an exact previous-day count reconciliation, never a career claim.

    Count reconciliation is not full identity or event-level certification.
    This is a retrospective pilot, not a point-in-time data archive.
    """
    from datetime import timedelta

    if type(target_date) is not date:
        raise ValueError("target_date must be a date")
    if season_type not in ("REGULAR", "PLAYOFFS"):
        raise ValueError("Invalid competition")
    if not espn_player_id:
        raise ValueError("Missing ESPN identity")
    cutoff = (target_date - timedelta(days=1)).isoformat()
    args = (str(espn_player_id), season_end, season_type, cutoff)
    prepare(db)
    coverage = db.execute(
        """SELECT observed_games, expected_games, reference, status
           FROM season_coverage WHERE espn_player_id=? AND season_end=?
           AND season_type=? AND cutoff=?""", args
    ).fetchone()
    rows = db.execute(
        """SELECT event_id, game_date, dd FROM sports_dd
           WHERE espn_player_id=? AND season_end=? AND season_type=?
           AND game_date<=? ORDER BY game_date,event_id""", args
    ).fetchall()
    complete = bool(all(row[2] is not None for row in rows) and coverage and coverage[3] == "COUNT_RECONCILED"
                    and coverage[2] and coverage[0] == coverage[1] == len(rows))
    # Later manual corrections cannot be used in a historical pregame estimate.
    late_review = db.execute(
        """SELECT 1 FROM game_dd_reconciliation r JOIN player_games g
           ON r.espn_player_id=g.espn_player_id AND r.event_id=g.event_id
           WHERE g.espn_player_id=? AND g.season_end=? AND g.season_type=?
           AND g.game_date<=? AND r.review_date>? LIMIT 1""", args + (cutoff,)
    ).fetchone()
    result = estimate_dd(
        [Game(row[0], date.fromisoformat(row[1]), row[2]) for row in rows if row[2] is not None],
        target_date=target_date, history_complete=complete and not late_review
    )
    result.update(missing_labels=sum(row[2] is None for row in rows), espn_player_id=str(espn_player_id), season_end=season_end,
                  season_type=season_type, cutoff=cutoff,
                  coverage_status="COUNT_RECONCILED" if complete else "UNVERIFIED",
                  late_review=bool(late_review), point_in_time_verified=False)
    return result
