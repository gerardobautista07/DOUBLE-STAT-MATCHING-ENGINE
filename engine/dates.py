from datetime import date


def completed_years(start: date, end: date) -> int:
    years = end.year - start.year

    if (end.month, end.day) < (start.month, start.day):
        years -= 1

    return years


def next_anniversary(start: date, reference: date) -> date:
    year = reference.year

    try:
        candidate = start.replace(year=year)
    except ValueError:
        candidate = date(year, 2, 28)

    if candidate < reference:
        try:
            candidate = start.replace(year=year + 1)
        except ValueError:
            candidate = date(year + 1, 2, 28)

    return candidate


def date_analysis(birth_date: str, debut_date: str, reference_date: str) -> dict:
    birth = date.fromisoformat(birth_date)
    debut = date.fromisoformat(debut_date)
    reference = date.fromisoformat(reference_date)

    if birth > reference:
        raise ValueError("La fecha de nacimiento está en el futuro")

    if debut > reference:
        raise ValueError("La fecha de debut está en el futuro")

    if debut < birth:
        raise ValueError("El debut no puede ser anterior al nacimiento")

    next_birthday = next_anniversary(birth, reference)
    next_debut_anniversary = next_anniversary(debut, reference)

    last_birthday = birth.replace(year=reference.year)
    if last_birthday > reference:
        try:
            last_birthday = birth.replace(year=reference.year - 1)
        except ValueError:
            last_birthday = date(reference.year - 1, 2, 28)

    return {
        "age_years": completed_years(birth, reference),
        "days_since_last_birthday": (reference - last_birthday).days,
        "days_until_next_birthday": (next_birthday - reference).days,
        "next_birthday": next_birthday.isoformat(),
        "days_since_debut": (reference - debut).days,
        "debut_years": completed_years(debut, reference),
        "next_debut_anniversary": next_debut_anniversary.isoformat(),
        "days_until_debut_anniversary": (
            next_debut_anniversary - reference
        ).days,
    }
