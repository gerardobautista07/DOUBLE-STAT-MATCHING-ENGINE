"""Strict retrospective dataset; no claim of point-in-time certification."""
from datetime import date
from data.sports_inputs import prepare
from sports_probability.advanced_features import advanced_features


def flatten(mapping, prefix=""):
    result = {}
    for key,value in mapping.items():
        name = prefix + key
        if isinstance(value,dict):
            result.update(flatten(value,name+"_"))
        elif value is None or type(value) in (int,float):
            result[name] = value
    return result


def build_dataset(db, *, start, end):
    if type(start) is not date or type(end) is not date or start>end:
        raise ValueError("Invalid date range")
    prepare(db)
    targets = db.execute("""SELECT espn_player_id,event_id,game_date,
        season_end,season_type,opponent_id,location,dd
        FROM sports_dd WHERE game_date BETWEEN ? AND ?
        ORDER BY game_date,espn_player_id,event_id""",
        (start.isoformat(),end.isoformat())).fetchall()
    examples = []
    excluded = {"unverified_or_insufficient_history":0,"missing_sports_window":0}
    for aid,event,day,year,kind,opponent,location,label in targets:
        result = advanced_features(db,espn_player_id=aid,season_end=year,
            season_type=kind,target_date=date.fromisoformat(day),
            opponent_id=opponent,location=location)
        if result["advanced"] is None or label is None:
            excluded["unverified_or_insufficient_history"] += 1
            continue
        recent = result["advanced"]["last_20"]
        if recent["sports_games"] != recent["games"]:
            excluded["missing_sports_window"] += 1
            continue
        features = flatten(result["features"],"dd_")
        features.update(flatten(result["advanced"],"sports_"))
        features["home"] = int(location=="HOME")
        features["playoffs"] = int(kind=="PLAYOFFS")
        examples.append({"espn_player_id":aid,"event_id":event,"game_date":day,
            "label":label,"features":features})
    return {"examples":examples,"targets":len(targets),"excluded":excluded,
            "point_in_time_verified":False,"scope":"RETROSPECTIVE_EXPERIMENTAL"}


def temporal_split(examples, *, validation_start, test_start):
    if type(validation_start) is not date or type(test_start) is not date or validation_start>=test_start:
        raise ValueError("Invalid split boundaries")
    result = {"train":[],"validation":[],"test":[]}
    for example in examples:
        day = date.fromisoformat(example["game_date"])
        group = "train" if day<validation_start else "validation" if day<test_start else "test"
        result[group].append(example)
    return result
