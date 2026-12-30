
from engine.gematria import calculate_gematria


DD_CIPHERS = calculate_gematria("DOUBLE DOUBLE")

DD_CATEGORIES = [
    "career_dd",
    "season_dd",
    "home_dd",
    "away_dd",
    "opponent_dd",
]

WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def classify_milestone(current, next_value):
    current_matches = [
        cipher
        for cipher, value in DD_CIPHERS.items()
        if value == current
    ]

    next_matches = [
        cipher
        for cipher, value in DD_CIPHERS.items()
        if value == next_value
    ]

    return {
        "current_matches": current_matches,
        "next_matches": next_matches,
        "classification": (
            "A" if current_matches
            else "B" if next_matches
            else "NO_MATCH"
        ),
    }


def build_milestones(player: dict) -> list:
    """
    Conserva exactamente los cinco hitos DD originales.
    """
    results = []

    for category in DD_CATEGORIES:
        current = player.get(category, 0)

        if not isinstance(current, int) or isinstance(current, bool):
            continue

        next_milestone = current + 1

        classification = classify_milestone(
            current,
            next_milestone,
        )

        results.append({
            "category": category,
            "current_dd": current,
            "next_milestone": next_milestone,
            **classification,
        })

    return results


def build_weekday_milestones(player: dict) -> list:
    """
    Calcula los hitos DD independientes para Monday-Sunday.
    No modifica los cinco hitos DD principales.
    """
    results = []

    weekday_counts = player.get("dd_by_weekday", {})

    for weekday in WEEKDAYS:
        current = weekday_counts.get(weekday, 0)

        if not isinstance(current, int) or isinstance(current, bool):
            continue

        next_milestone = current + 1

        classification = classify_milestone(
            current,
            next_milestone,
        )

        results.append({
            "category": f"{weekday.lower()}_dd",
            "weekday": weekday,
            "current_dd": current,
            "next_milestone": next_milestone,
            **classification,
        })

    return results


def build_game_milestones(player: dict) -> list:
    """
    Calcula los próximos hitos de partidos disputados.
    """
    categories = [
        "career_games",
        "season_games",
        "home_games",
        "away_games",
        "opponent_games",
    ]

    results = []

    for category in categories:
        if category not in player:
            continue

        current = player[category]

        if not isinstance(current, int) or isinstance(current, bool):
            continue

        results.append({
            "category": category,
            "current_games": current,
            "next_milestone": current + 1,
        })

    return results
