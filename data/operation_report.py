"""Compact, inspectable evidence from the actual universal export."""

from collections import Counter
from data.matchup import group
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import shutil


def publish(folder=Path("informes"), out=Path("reports/operation")):
    out.mkdir(exist_ok=True, parents=True)
    for name in (
        "cobertura.json",
        "cdn.json",
        "universal/resumen.json",
        "universal/jornada.csv",
    ):
        shutil.copyfile(folder / name, out / Path(name).name)
    summary = json.loads((out / "resumen.json").read_text())
    coverage = json.loads((out / "cobertura.json").read_text())
    fixtures = {}
    seen = set()
    teams = Counter()
    statuses = Counter()
    links = 0
    stamp = datetime.now(timezone.utc)
    future = set()
    scored = 0
    with gzip.open(folder / "universal/jugadores.jsonl.gz", "rt") as stream, (
        out / "jugadores.jsonl"
    ).open("w") as dest:
        for line in stream:
            r = json.loads(line)
            p = r["player"]
            if p["player_id"] in seen:
                raise ValueError("Duplicate roster key")
            seen.add(p["player_id"])
            teams[p.get("team")] += 1
            statuses[r["status"]] += 1
            game = p.get("next_game") or {}
            if game.get("scheduled_at"):
                gid = game["game_id"]
                if (
                    datetime.fromisoformat(game["scheduled_at"].replace("Z", "+00:00"))
                    > stamp
                ):
                    future.add(gid)
                    scored += r["sports"]["probability"] is not None
                fixtures.setdefault(gid, game)
            if r["analysis"].get("ranked_links"):
                links += 1
            data = {
                key: p.get(key)
                for key in (
                    "player_id",
                    "full_name",
                    "nba_player_id",
                    "espn_player_id",
                    "identity_status",
                    "identity_reference",
                    "team",
                    "coverage",
                    "cutoff",
                    "next_game",
                )
            }
            data.update(
                availability=r["availability"],
                availability_group=group(r["availability"]),
                matchup=r.get("matchup"),
                rotation=r.get("rotation"),
                availability_report=r.get("availability_report"),
                participation_probability=None,
                conditional_on_playing=True,
                probability=r["sports"]["probability"],
                sports_status=r["sports"]["status"],
                grade=r["grade"],
                links=r["analysis"].get("ranked_links", [])[:3],
                warnings=r["warnings"],
            )
            print(json.dumps(data, ensure_ascii=False, allow_nan=False), file=dest)
    if (
        len(seen) != summary["roster"]
        or len(seen) != coverage["candidates"]
        or coverage["espn_teams"] != 30
    ):
        raise ValueError("Roster mismatch")
    if not future or not scored or not links:
        raise ValueError("No verifiable future slate or missing engine output")
    meta = dict(
        run=os.getenv("GITHUB_RUN_ID"),
        commit=os.getenv("GITHUB_SHA"),
        checked=stamp.isoformat(),
        teams=teams,
        statuses=statuses,
        players_with_links=links,
        upcoming=sorted(future),
        future_probabilities=scored,
        fixtures=fixtures,
    )
    (out / "evidencia.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    publish()
