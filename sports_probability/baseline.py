"""Independent DD baseline; no gematria or betting inputs."""
from dataclasses import dataclass
from datetime import date

MODEL_VERSION = "historical-beta-v1"


@dataclass(frozen=True)
class Game:
    event_id: str
    game_date: date
    dd: int


def estimate_dd(games, *, target_date, history_complete=False):
    """Estimate DD conditional on playing, using strictly earlier games.

    history_complete must be certified by the caller for the supplied
    observation window. This baseline is not a calibrated forecast.
    """
    if type(target_date) is not date:
        raise ValueError("target_date must be a date")
    seen = set()
    prior = []
    for game in games:
        if type(game.game_date) is not date or not game.event_id:
            raise ValueError("Invalid game identity/date")
        if type(game.dd) is not int or game.dd not in (0, 1):
            raise ValueError("DD must be 0 or 1")
        if game.event_id in seen:
            raise ValueError("Duplicate event")
        seen.add(game.event_id)
        if game.game_date < target_date:
            prior.append(game)
    n = len(prior)
    k = sum(game.dd for game in prior)
    result = {
        "model_version": MODEL_VERSION,
        "target_date": target_date.isoformat(),
        "games": n,
        "dd": k,
        "probability": None,
        "conditional_on_playing": True,
        "calibrated": False,
        "status": "INSUFFICIENT_HISTORY",
    }
    if history_complete is True and n >= 20:
        result["probability"] = (k + 1) / (n + 2)
        result["status"] = "EXPERIMENTAL_BASELINE"
    return result
