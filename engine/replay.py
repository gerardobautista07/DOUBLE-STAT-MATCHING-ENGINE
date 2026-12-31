"""Retrospective appearances only. The target contributes fixture metadata, never stats."""

from datetime import date, timedelta
import json
from data.history_queries import historical_input
from data.decoder_adapter import payload
from engine.decoder import decode_game
from engine.scenarios import summarize
from sports_probability.daily import inputs


def replay(args):
    p, sports, windows = args
    history = p["game_history"]
    rows = []
    for target in history:
        day = target["game_date"]
        if not any(a <= day <= b for a, b in windows):
            continue
        prior = [r for r in history if r["game_date"] < day]
        previous = [r for r in sports if r[1] < day]
        result = next((r[5] for r in sports if r[0] == target["game_id"]), None)
        row = dict(player=p["player_id"], event=target["game_id"], day=day, dd=result)
        rows.append(row)
        if len(previous) < 20 or any(r[5] is None for r in previous) or result is None:
            continue
        if len(previous) != len(prior):
            raise ValueError("Mismatched histories")
        d = date.fromisoformat(day)
        game = {
            k: target[k]
            for k in (
                "game_date",
                "team",
                "opponent",
                "location",
                "season",
                "season_type",
                "arena",
            )
        }
        record = dict(
            p,
            **game,
            next_game=game,
            game_history=prior,
            cutoff=str(d - timedelta(days=1))
        )
        if (record.get("debut_date") or "") >= day:
            record["debut_date"] = None
        stats, _ = summarize(record, d)
        record["observed"] = {
            k: (
                v
                if not v.get("incomplete")
                and (v["games"] or p["coverage"] == "CERTIFIED")
                else None
            )
            for k, v in stats.items()
        }
        decoded = decode_game(player_id=p["player_id"], **payload(record))
        links = decoded["ranked_links"]
        row.update(
            baseline=(1 + sum(r[5] for r in previous)) / (len(previous) + 2),
            grade=links[0]["grade"] if links else None,
            primary=any(r["primary"] for r in links),
            direct=any(r.get("direct_dd") for r in links),
            bridges=bool(decoded["numerical_bridges"]),
            searched=len(decoded["catalog"]) * 8,
        )
    return rows


def generate(db, snapshot, windows):
    from concurrent.futures import ProcessPoolExecutor

    histories = inputs(db, str(date.fromisoformat(snapshot) - timedelta(days=1)))
    jobs = []
    for (key,) in db.execute(
        "SELECT candidate_key FROM dd_snapshot WHERE snapshot=? AND status IN ('CERTIFIED','COUNT_RECONCILED') ORDER BY candidate_key",
        (snapshot,),
    ):
        p = historical_input(db, key, snapshot)
        p["player_id"] = key
        jobs.append((p, histories.get(p["espn_player_id"], []), windows))
    with ProcessPoolExecutor(max_workers=3) as pool:
        for batch in pool.map(replay, jobs):
            yield from batch


if __name__ == "__main__":
    import sys
    from data.history_store import connect_history

    windows = [("2026-11-26", "2026-11-29"), ("2026-12-26", "2026-12-29")]
    with connect_history(sys.argv[1]) as db, open(sys.argv[3], "x") as stream:
        for row in generate(db, sys.argv[2], windows):
            print(json.dumps(row), file=stream)
