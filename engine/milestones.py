DD_CIPHERS = {
    "Ordinal": 118,
    "Reduction": 46,
    "Reverse Ordinal": 206,
    "Reverse Reduction": 62,
}


DD_CATEGORIES = [
    "career_dd",
    "season_dd",
    "home_dd",
    "away_dd",
    "opponent_dd",
]


def build_milestones(player: dict) -> list:
    results = []

    for category in DD_CATEGORIES:
        current = player[category]
        next_milestone = current + 1

        matches = [
            cipher
            for cipher, value in DD_CIPHERS.items()
            if value == next_milestone
        ]

        results.append({
            "category": category,
            "current_dd": current,
            "next_milestone": next_milestone,
            "exact_matches": matches,
        })

    return results
