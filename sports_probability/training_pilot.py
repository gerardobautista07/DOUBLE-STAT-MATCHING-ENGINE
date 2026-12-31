"""Retrospective experimental evaluation; never publish live probabilities."""
import argparse
import json
from datetime import date
from pathlib import Path
from data.history_store import connect_history
from sports_probability.training_dataset import build_dataset, temporal_split
from sports_probability.logistic import LogisticDD, evaluate


class HistoricalBaseline:
    def predict(self, features):
        return (features["dd_season_dd"]+1)/(features["dd_season_games"]+2)


def run(db, *, start, end, validation_start, test_start):
    if not start < validation_start < test_start <= end:
        raise ValueError("Invalid temporal boundaries")
    dataset = build_dataset(db,start=start,end=end)
    groups = temporal_split(dataset["examples"],validation_start=validation_start,test_start=test_start)
    counts = {k:{"n":len(v),"positive":sum(e["label"] for e in v),
                 "negative":sum(1-e["label"] for e in v)} for k,v in groups.items()}
    report = {"targets":dataset["targets"],"excluded":dataset["excluded"],
              "accepted":len(dataset["examples"]),"splits":counts,
              "point_in_time_verified":False,"status":"INSUFFICIENT_SAMPLE",
              "boundaries":{"start":str(start),"end":str(end),
                            "validation_start":str(validation_start),"test_start":str(test_start)}}
    report["history_rows"] = db.execute("SELECT COUNT(*) FROM player_games").fetchone()[0]
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='sports_game_stats' AND type='table'").fetchone()
    report["sports_rows"] = db.execute("SELECT COUNT(*) FROM sports_game_stats").fetchone()[0] if exists else 0
    # Provisional pilot gates, not statistical power guarantees.
    if any(c["n"]<minimum or min(c["positive"],c["negative"])<10
           for c,minimum in zip(counts.values(),(200,50,50))):
        return report
    model = LogisticDD().fit(groups["train"])
    baseline = HistoricalBaseline()
    report["metrics"] = {k:{"logistic":evaluate(model,groups[k]),
                             "historical":evaluate(baseline,groups[k])}
                         for k in ("validation","test")}
    report["status"] = "EXPERIMENTAL_EVALUATED"
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    for key in ("start","end","validation-start","test-start"):
        p.add_argument("--"+key,type=date.fromisoformat,required=True)
    a = p.parse_args()
    if not a.db.is_file():
        p.error("Existing database required")
    db = connect_history(a.db)
    try:
        result = run(db,start=a.start,end=a.end,validation_start=a.validation_start,test_start=a.test_start)
    finally:
        db.close()
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
