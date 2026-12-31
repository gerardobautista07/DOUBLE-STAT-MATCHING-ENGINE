from datetime import date
from calendar import monthrange


def completed_years(start: date, end: date) -> int:
    if end < start:
        raise ValueError("Intervalo invertido")
    years = end.year - start.year

    if end < anniversary_date(start, end.year):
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



def digit_sum(number: int) -> int:
    return sum(int(digit) for digit in str(number))


def digital_root(number: int) -> int:
    while number >= 10:
        number = digit_sum(number)
    return number


def calendar_interval(start: date, end: date) -> dict:
    """Intervalo exacto, sin dividir días entre 30 ni 365.

    Meses calendario se anclan al día original, truncando al último día
    del mes cuando es necesario. Las fechas son inclusivas solo como cortes,
    la distancia se calcula con diferencia exclusiva de días.
    """
    if end < start:
        raise ValueError("Intervalo invertido")
    months = (end.year - start.year) * 12 + end.month - start.month
    def anchor(n):
        year, month0 = divmod(start.year * 12 + start.month - 1 + n, 12)
        return date(year, month0 + 1, min(start.day, monthrange(year, month0 + 1)[1]))
    if anchor(months) > end:
        months -= 1
    residual = (end - anchor(months)).days
    total = (end-start).days
    return {"total_days": total, "weeks": total//7, "remaining_week_days": total%7,
            "total_months": months, "years": months//12, "months": months%12,
            "remaining_days": residual}


def date_numerology(value: str) -> dict:
    """Las seis operaciones de fecha solicitadas; sin concatenaciones implícitas."""
    d = date.fromisoformat(value)
    month, day, year = d.month, d.day, d.year
    century, short_year = divmod(year, 100)
    values = [
        ("month_day_century_year", f"{month}+{day}+{century}+{short_year}", month+day+century+short_year),
        ("month_day_year_digits", f"{month}+{day}+digit_sum({year})", month+day+digit_sum(year)),
        ("all_digits", f"digit_sum({month:02d}{day:02d}{year:04d})", digit_sum(month)+digit_sum(day)+digit_sum(year)),
        ("month_day_short_year", f"{month}+{day}+{short_year}", month+day+short_year),
        ("short_year_digits", f"digit_sum({month})+digit_sum({day})+digit_sum({short_year})", digit_sum(month)+digit_sum(day)+digit_sum(short_year)),
        ("all_digits_reduced", "digital_root(all_digits)", digital_root(digit_sum(month)+digit_sum(day)+digit_sum(year))),
    ]
    return {"date": d.isoformat(), "weekday": ("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday")[d.weekday()],
            "day_of_year": d.timetuple().tm_yday,
            "days_left_in_year": (date(year,12,31)-d).days,
            "values": [{"key":key,"operation":operation,"value":number} for key,operation,number in values]}


def birthday_context(birth_date: str, reference_date: str) -> dict:
    """Permite edad y cumpleaños sin inventar una fecha de debut."""
    birth, reference = date.fromisoformat(birth_date), date.fromisoformat(reference_date)
    if birth > reference:
        raise ValueError("Nacimiento posterior al corte")
    last, upcoming = last_anniversary(birth,reference), next_anniversary(birth,reference)
    return {"birth_date":birth.isoformat(),"reference_date":reference.isoformat(),
            "age":calendar_interval(birth,reference),"last_birthday":last.isoformat(),
            "next_birthday":upcoming.isoformat(),"since_birthday":calendar_interval(last,reference),
            "until_birthday":calendar_interval(reference,upcoming)}
