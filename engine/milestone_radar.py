"""Exact milestone evidence from reconciled conditional projections."""
from engine.gematria import calculate_gematria
from engine.numbers import numerical_paths, MAX_NUMBER


def scan_milestones(projection, expressions=None):
    """Return direct and bounded chained matches, never a probability or career certificate."""
    if projection.get("coverage_status") != "COUNT_RECONCILED":
        raise ValueError("Reconciled scope required.")
    if not projection["applies"]:
        return []
    phrases = dict(expressions or {})
    phrases["double_double"] = "DOUBLE DOUBLE"
    targets = {}
    for role, phrase in phrases.items():
        for cipher, value in calculate_gematria(phrase).items():
            targets.setdefault(value, []).append((role, phrase, cipher))
    targets.setdefault(666, []).append(("symbolic", "Revelation 13:18", None))
    evidence = []
    for counter, condition in (("games", "PLAYS"), ("dd", "PLAYS_DD")):
        current = projection["current"][counter]
        future = projection["outcomes"]["PLAYS_DD"][counter]
        if type(current) is not int or type(future) is not int or not 0 <= current < future <= MAX_NUMBER or future != current + 1:
            raise ValueError("Invalid milestone counters.")
        if counter == "games" and projection["outcomes"]["PLAYS_NO_DD"][counter] != future:
            raise ValueError("Inconsistent game projection.")
        if projection["outcomes"]["DNP"][counter] != current:
            raise ValueError("Inconsistent DNP projection.")
        if counter == 'dd' and projection['outcomes']['PLAYS_NO_DD'][counter] != current:
            raise ValueError('Inconsistent no-DD projection.')
        for relation in numerical_paths(future):
            for role, phrase, cipher in targets.get(relation["output"], []):
                evidence.append({"scope": projection["scope"], "counter": counter,
                    "current": current, "milestone": future, "condition": condition,
                    "operation": relation["operation"], "value": relation["output"],
                    "path": relation["path"],
                    "expression_role": role, "expression": phrase, "cipher": cipher})
    return evidence


def game_alerts(projections):
    """Only the reconciled GP counter and applicability govern this alert."""
    alerts = []
    for p in projections:
        if (p.get("coverage_status") == "COUNT_RECONCILED" and p["applies"]
                and p["current"]["games"] == 665 and p["scope"] not in alerts):
            alerts.append(p["scope"])
    return alerts
