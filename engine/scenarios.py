"""Conditional DD scenarios using only explicit reconciled query scopes.

No scoring or probability. A non-matching scope does not increment; a missing
scope is never equivalent to zero. This module is not a career certificate.
"""
from datetime import date, timedelta
from data.history_queries import query_dd, HistoryCoverageError, COMPETITIONS
from data.history_store import iso_date
from data.season_calendar import in_season
from engine.gematria import calculate_gematria, normalize_text

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
OUTCOMES = ("PLAYS_DD", "PLAYS_NO_DD", "DNP")


def validate_context(context, cutoff):
    day = date.fromisoformat(iso_date(context["game_date"]))
    # Daily pilot: no same-day results and no missing intervening days.
    if day - timedelta(days=1) != date.fromisoformat(iso_date(cutoff)):
        raise ValueError("Scenario requires the previous Eastern calendar day as cutoff.")
    if not in_season(day, context["season_end"], context["season_type"]):
        raise ValueError("Scenario season/date mismatch.")
    if context["location"] not in ("HOME","AWAY"):
        raise ValueError("Unknown location.")
    for key in ("team_id","opponent_id"):
        if not isinstance(context[key],str) or not context[key].strip():
            raise ValueError("Missing team ID.")
    if context["team_id"]==context["opponent_id"]:
        raise ValueError("Team and opponent must differ.")
    return day


def project_query(result, context):
    """Project three counterfactuals from an explicit statistical query."""
    day=validate_context(context,result["cutoff"])
    if result["coverage_status"]!="COUNT_RECONCILED":
        raise HistoryCoverageError("Unreconciled scope.")
    games,dd=result["games"],result["dd"]
    if type(games) is not int or type(dd) is not int or not 0<=dd<=games:
        raise ValueError("Invalid counters.")
    scope=result["scope"]
    applies=(context["season_end"] in scope["seasons"]
             and context["season_type"] in scope["season_types"])
    for field in ("team_id","opponent_id","location"):
        applies=applies and (scope[field] is None or str(scope[field])==context[field])
    applies=applies and (scope["weekday"] is None or scope["weekday"]==WEEKDAYS[day.weekday()])
    applies=applies and (scope["month"] is None or scope["month"]==day.month)
    # Query's default end_date is the cutoff, not an intended permanent bound.
    # A custom historical end before cutoff makes the scope fixed in the past.
    applies=applies and (scope["end_date"]==result["cutoff"])
    applies=applies and (scope["start_date"] is None or scope["start_date"]<=day.isoformat())
    return {"scope":scope,"coverage_status":result["coverage_status"],
            "applies":bool(applies),"current":{"games":games,"dd":dd},
            "last_dd_date":result["last_dd_date"],"last_game_date":result["last_game_date"],
            "outcomes":{outcome:{"games":games+int(applies and outcome!="DNP"),
                                 "dd":dd+int(applies and outcome=="PLAYS_DD")}
                        for outcome in OUTCOMES}}


def direct_dd_matches(projection, expressions):
    """Exact equality on the conditional +1 DD; no matches from static counters."""
    if not projection["applies"]:
        return []
    milestone=projection["outcomes"]["PLAYS_DD"]["dd"]
    results=[]
    for role, phrase in expressions.items():
        if not isinstance(phrase,str) or not normalize_text(phrase):
            raise ValueError("Empty expression.")
        for cipher,value in calculate_gematria(phrase).items():
            if value==milestone:
                results.append({"operation":"EXACT_EQUALITY","value":value,
                                "expression_role":role,"expression":phrase,"cipher":cipher,
                                "condition":"PLAYS_DD"})
    return results


def evaluate_scope(db, aid, context, cutoff, seasons, season_types, *, expressions=None, **filters):
    """Public entrypoint. Never accept raw partial counters in place of query_dd."""
    validate_context(context,cutoff)
    try:
        result=query_dd(db,aid,seasons,season_types,cutoff,**filters)
    except HistoryCoverageError as error:
        return {"status":"PENDING_COVERAGE","reason":str(error),"projection":None,"matches":[]}
    projected=project_query(result,context)
    references={"double_double":"DOUBLE DOUBLE",**(expressions or {})}
    references["double_double"]="DOUBLE DOUBLE"
    return {"status":"COUNT_RECONCILED","projection":projected,
            "matches":direct_dd_matches(projected,references)}
