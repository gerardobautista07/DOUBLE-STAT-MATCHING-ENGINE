"""Fixed symbolic references and explicit game-context expressions."""
from engine.gematria import normalize_text, calculate_gematria

SYMBOLIC_REFERENCES = {
    "double_double": "DOUBLE DOUBLE",
    "revelation": "REVELATION",
    "mark_of_beast": "THE MARK OF THE BEAST",
    "number_of_beast": "NUMBER OF THE BEAST",
    "skull_crossbones": "SKULL AND CROSSBONES",
    "mars": "MARS",
    "saturn": "SATURN",
    "kobe_bean_bryant": "KOBE BEAN BRYANT",
}


def build_catalog(*, player=None, first_name=None, last_name=None,
                  team=None, opponent=None, arena=None,
                  team_short=None, opponent_short=None,
                  team_city=None, opponent_city=None, team_abbreviation=None,
                  opponent_abbreviation=None, team_conference=None,
                  opponent_conference=None, team_division=None, opponent_division=None,
                  weekday=None, month=None, player_aliases=(), team_aliases=(),
                  opponent_aliases=(), arena_aliases=()):
    """Use supplied names only; never infer missing identities or aliases."""
    result = dict(SYMBOLIC_REFERENCES)
    for role, phrase in (
        ("player", player), ("first_name", first_name),
        ("last_name", last_name), ("team", team),
        ("opponent", opponent), ("arena", arena),
        ("team_short", team_short), ("opponent_short", opponent_short),
        ("team_city", team_city), ("opponent_city", opponent_city),
        ("team_abbreviation", team_abbreviation), ("opponent_abbreviation", opponent_abbreviation),
        ("team_conference", team_conference), ("opponent_conference", opponent_conference),
        ("team_division", team_division), ("opponent_division", opponent_division),
        ("weekday", weekday), ("month", month),
    ):
        if phrase is None:
            continue
        if not isinstance(phrase, str) or not normalize_text(phrase):
            raise ValueError("Invalid expression: " + role)
        result[role] = phrase.strip()
        if role in ("player", "first_name", "last_name"):
            result[role + "_dd"] = phrase.strip() + " DOUBLE DOUBLE"
    for role, aliases in (("player",player_aliases),("team",team_aliases),
                          ("opponent",opponent_aliases),("arena",arena_aliases)):
        if not isinstance(aliases,(list,tuple)):
            raise ValueError("Aliases must be a list or tuple")
        seen={normalize_text(v) for k,v in result.items() if k==role or k.startswith(role+"_")}
        for i,phrase in enumerate(aliases):
            if not isinstance(phrase,str) or not normalize_text(phrase):
                raise ValueError("Invalid alias: "+role)
            normalized=normalize_text(phrase)
            if normalized in seen:
                continue
            seen.add(normalized)
            key=f"{role}_alias_{i}"
            result[key]=phrase.strip()
            if role=="player":
                result[key+"_dd"]=phrase.strip()+" DOUBLE DOUBLE"
    return result

def catalog_values(catalog):
    """Expose all eight canonical cipher values without duplicating formulas."""
    return {role:{"expression":phrase,"ciphers":calculate_gematria(phrase)}
            for role,phrase in catalog.items()}

