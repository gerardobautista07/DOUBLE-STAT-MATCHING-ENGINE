"""Validation windows for explicitly labeled NBA seasons (Eastern dates)."""
from datetime import date


def season_window(season_end: int, season_type: str):
    """Return inclusive bounds; season identity comes from source metadata.

    The 2019-20 playoffs ended on October 11, 2020 (NBA Finals game
    0041900406). This is not a rule for inferring a season from a date.
    """
    if type(season_end) is not int or not 2004 <= season_end <= 9999:
        raise ValueError("Temporada fuera de alcance.")
    if season_type not in ("REGULAR", "PLAYOFFS"):
        raise ValueError("Tipo de temporada inválido.")
    end = (date(2020, 10, 11)
           if season_end == 2020 and season_type == "PLAYOFFS"
           else date(season_end, 9, 30))
    return date(season_end - 1, 7, 1), end


def in_season(day, season_end, season_type):
    if isinstance(day, str):
        day = date.fromisoformat(day)
    start, end = season_window(season_end, season_type)
    return start <= day <= end
