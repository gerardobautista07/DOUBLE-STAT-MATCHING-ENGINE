
from collections import defaultdict

from data.nba_teams import NBA_TEAMS
from engine.gematria import calculate_gematria


DOUBLE_DOUBLE = "DOUBLE DOUBLE"


def build_team_gematria_catalog():
    catalog = []

    for team in NBA_TEAMS:
        expressions = [
            team["name"],
            team["city"],
            team["nickname"],
            team["abbreviation"],
            *team["aliases"],
        ]

        unique_expressions = list(dict.fromkeys(expressions))

        for expression in unique_expressions:
            catalog.append({
                "team": team["name"],
                "expression": expression,
                "type": "team_name_variant",
                "gematria": calculate_gematria(expression),
            })

        combinations = [
            (team["name"] + " " + DOUBLE_DOUBLE, "full_team_plus_dd"),
            (team["nickname"] + " " + DOUBLE_DOUBLE, "nickname_plus_dd"),
            (team["city"] + " " + DOUBLE_DOUBLE, "city_plus_dd"),
            (team["abbreviation"] + " " + DOUBLE_DOUBLE, "abbreviation_plus_dd"),
        ]

        for expression, combination_type in combinations:
            catalog.append({
                "team": team["name"],
                "expression": expression,
                "type": combination_type,
                "gematria": calculate_gematria(expression),
            })

    return catalog


def find_team_gematria_matches(catalog=None):
    if catalog is None:
        catalog = build_team_gematria_catalog()

    index = defaultdict(list)

    for item in catalog:
        for cipher, value in item["gematria"].items():
            if isinstance(value, int):
                index[(cipher, value)].append({
                    "team": item["team"],
                    "expression": item["expression"],
                    "type": item["type"],
                    "value": value,
                })

    matches = []

    for (cipher, value), entries in index.items():
        if len(entries) < 2:
            continue

        matches.append({
            "cipher": cipher,
            "value": value,
            "matches": entries,
        })

    return sorted(
        matches,
        key=lambda item: (item["cipher"], item["value"])
    )
