"""Fixed symbolic references and explicit game-context expressions."""
from engine.gematria import normalize_text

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
                  team_short=None, opponent_short=None):
    """Use supplied names only; never infer missing identities or aliases."""
    result = dict(SYMBOLIC_REFERENCES)
    for role, phrase in (
        ("player", player), ("first_name", first_name),
        ("last_name", last_name), ("team", team),
        ("opponent", opponent), ("arena", arena),
        ("team_short", team_short), ("opponent_short", opponent_short),
    ):
        if phrase is None:
            continue
        if not isinstance(phrase, str) or not normalize_text(phrase):
            raise ValueError("Invalid expression: " + role)
        result[role] = phrase.strip()
        if role in ("player", "first_name", "last_name"):
            result[role + "_dd"] = phrase.strip() + " DOUBLE DOUBLE"
    return result
