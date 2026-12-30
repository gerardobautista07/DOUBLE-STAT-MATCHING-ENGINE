from datetime import date


def completed_years(start: date, end: date) -> int:
    years = end.year - start.year

    if (end.month, end.day) < (start.month, start.day):
        years -= 1

    return years


def anniversary_date(start: date, year: int) -> date:
    try:
        return start.replace(year=year)
    except ValueError:
        return date(year, 2, 28)


def next_anniversary(start: date, reference: date) -> date:
    candidate = anniversary_date(start, reference.year)

    if candidate < reference:
        candidate = anniversary_date(start, reference.year + 1)

    return candidate


def last_anniversary(start: date, reference: date) -> date:
    candidate = anniversary_date(start, reference.year)

    if candidate > reference:
        candidate = anniversary_date(start, reference.year - 1)

    return candidate


def date_analysis(
    birth_date: str,
    debut_date: str,
    reference_date: str,
) -> dict:

    birth = date.fromisoformat(birth_date)
    debut = date.fromisoformat(debut_date)
    reference = date.fromisoformat(reference_date)

    if birth > reference:
        raise ValueError(
            "La fecha de nacimiento está en el futuro"
        )

    if debut > reference:
        raise ValueError(
            "La fecha de debut está en el futuro"
        )

    if debut < birth:
        raise ValueError(
            "El debut no puede ser anterior al nacimiento"
        )

    last_birthday = last_anniversary(birth, reference)
    next_birthday = next_anniversary(birth, reference)

    last_debut_anniversary = last_anniversary(
        debut,
        reference,
    )

    next_debut_anniversary = next_anniversary(
        debut,
        reference,
    )

    return {
        "reference_date": reference.isoformat(),

        "age_years": completed_years(birth, reference),

        "birth_weekday": birth.strftime("%A"),

        "last_birthday": last_birthday.isoformat(),

        "days_since_last_birthday": (
            reference - last_birthday
        ).days,

        "next_birthday": next_birthday.isoformat(),

        "days_until_next_birthday": (
            next_birthday - reference
        ).days,

        "days_since_debut": (
            reference - debut
        ).days,

        "debut_weekday": debut.strftime("%A"),

        "debut_years": completed_years(debut, reference),

        "last_debut_anniversary": (
            last_debut_anniversary.isoformat()
        ),

        "next_debut_anniversary": (
            next_debut_anniversary.isoformat()
        ),

        "days_until_debut_anniversary": (
            next_debut_anniversary - reference
        ).days,

        "reference_weekday": reference.strftime("%A"),

        "day_of_year": reference.timetuple().tm_yday,

        "days_remaining_in_year": (
            date(reference.year, 12, 31) - reference
        ).days,
    }


def event_date_analysis(event_date: str) -> dict:
    event = date.fromisoformat(event_date)

    return {
        "event_date": event.isoformat(),
        "weekday": event.strftime("%A"),
        "day": event.day,
        "month": event.month,
        "year": event.year,
        "day_of_year": event.timetuple().tm_yday,
        "days_remaining_in_year": (
            date(event.year, 12, 31) - event
        ).days,
        "date_sum": (
            event.month + event.day + sum(
                int(digit) for digit in str(event.year)
            )
        ),
        "date_digit_sum": sum(
            int(digit)
            for digit in event.strftime("%Y%m%d")
        ),
    }
