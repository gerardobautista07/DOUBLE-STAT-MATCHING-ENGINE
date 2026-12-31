"""Exact temporal evidence; concatenations are explicitly labeled."""
from datetime import date
from engine.dates import calendar_interval, birthday_context, last_anniversary, next_anniversary, date_numerology
from engine.gematria import calculate_gematria


def temporal_matches(reference_date, *, birth_date=None, debut_date=None,
                     last_dd_date=None, expressions=None):
    reference = date.fromisoformat(reference_date)
    phrases = dict(expressions or {})
    phrases["double_double"] = "DOUBLE DOUBLE"
    targets = {}
    for role, phrase in phrases.items():
        for cipher, value in calculate_gematria(phrase).items():
            targets.setdefault(value, []).append((role, phrase, cipher))
    facts = []
    def interval(role, start, end):
        values = calendar_interval(start, end)
        for key in ("total_days", "weeks", "total_months", "years"):
            facts.append((role, start.isoformat(), end.isoformat(), key, values[key]))
        for unit, remainder in (("weeks", "remaining_week_days"),
                                ("total_months", "remaining_days")):
            a, b = values[unit], values[remainder]
            if a > 0:
                facts.append((role, start.isoformat(), end.isoformat(),
                              f"CONCAT_{unit}_{remainder}", int(f"{a}{b}")))
    if birth_date:
        birth = date.fromisoformat(birth_date)
        interval("age", birth, reference)
        interval("since_birthday", last_anniversary(birth, reference), reference)
        interval("until_birthday", reference, next_anniversary(birth, reference))
    if debut_date:
        debut = date.fromisoformat(debut_date)
        if birth_date and debut < date.fromisoformat(birth_date):
            raise ValueError("Debut precedes birth.")
        interval("since_debut", debut, reference)
        interval("since_debut_anniversary", last_anniversary(debut, reference), reference)
        interval("until_debut_anniversary", reference, next_anniversary(debut, reference))
    if last_dd_date:
        interval("since_last_dd", date.fromisoformat(last_dd_date), reference)
    calendar = date_numerology(reference_date)
    for key in ("day_of_year", "days_left_in_year"):
        facts.append(("game_date", reference_date, reference_date, key, calendar[key]))
    for item in calendar["values"]:
        facts.append(("game_date", reference_date, reference_date, item["key"], item["value"]))
    return [{"temporal_role": role, "start_date": start, "end_date": end,
             "operation": operation, "value": value, "expression_role": target_role,
             "expression": phrase, "cipher": cipher}
            for role, start, end, operation, value in facts
            if value > 0
            for target_role, phrase, cipher in targets.get(value, [])]
