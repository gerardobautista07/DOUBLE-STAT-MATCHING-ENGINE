"""Compare normalized evidence without promoting unverified source identities."""
FIELDS = ("nba_player_id", "nba_game_id", "season_type", "location", "dd")


def compare_game(left, right):
    """Require a verified common NBA identity before comparing observations."""
    for row in (left, right):
        if row.get("identity_verified") is not True:
            return {"status": "IDENTITY_UNVERIFIED"}
        if any(row.get(k) is None or row.get(k) == "" for k in FIELDS):
            return {"status": "INCOMPLETE_EVIDENCE"}
        if type(row["dd"]) is not int or row["dd"] not in (0, 1):
            return {"status": "INVALID_DD"}
        if row["season_type"] not in ("REGULAR", "PLAYOFFS") or row["location"] not in ("HOME", "AWAY"):
            return {"status": "INVALID_CONTEXT"}
        if not row.get("source_family") or not row.get("reference"):
            return {"status": "MISSING_PROVENANCE"}
    if any(str(left[k]) != str(right[k]) for k in ("nba_player_id", "nba_game_id")):
        return {"status": "IDENTITY_MISMATCH"}
    if left["source_family"] == right["source_family"]:
        return {"status": "SAME_SOURCE_FAMILY"}
    differences = {k: [left[k], right[k]] for k in ("season_type", "location", "dd") if left[k] != right[k]}
    return {"status": "DISCREPANCY" if differences else "GAME_EVIDENCE_MATCHED",
            "differences": differences, "references": [left["reference"], right["reference"]],
            "season_complete": False, "point_in_time_verified": False}
