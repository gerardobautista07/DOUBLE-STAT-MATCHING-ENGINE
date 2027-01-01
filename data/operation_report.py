"""Compact, inspectable evidence from the actual universal export."""

from collections import Counter
from data.matchup import group
from datetime import datetime, timezone
import gzip
import hashlib
import lzma
from tempfile import TemporaryDirectory
import json
import os
from pathlib import Path
import shutil

LARGE = ("jornada.csv", "jugadores.jsonl")


def restore(folder, dest):
    """Reconstruct exact report bytes without replacing a divergent local copy."""
    manifest = json.loads((folder / "archive.json").read_text())
    dest.mkdir(parents=True, exist_ok=True)
    raw = {}
    for name in LARGE:
        data = lzma.decompress((folder / (name + ".xz")).read_bytes())
        if fingerprint(data) != manifest[name]:
            raise ValueError(f"Invalid report: {name}")
        if (dest / name).exists() and (dest / name).read_bytes() != data:
            raise FileExistsError(dest / name)
        raw[name] = data
    for name, data in raw.items():
        if not (dest / name).exists():
            with (dest / name).open("xb") as stream:
                stream.write(data)


def fingerprint(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def compact(folder):
    manifest = {}
    with TemporaryDirectory(dir=folder) as tmp:
        staging = Path(tmp)
        for name in LARGE:
            raw = (folder / name).read_bytes()
            manifest[name] = fingerprint(raw)
            (staging / (name + ".xz")).write_bytes(lzma.compress(raw, preset=5))
        (staging / "archive.json").write_text(json.dumps(manifest, indent=2) + "\n")
        restore(staging, folder)
        for path in staging.iterdir():
            path.replace(folder / path.name)
    for name in LARGE:
        (folder / name).unlink()


def publish(folder=Path("informes"), out=Path("reports/operation")):
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out) as tmp:
        staging = Path(tmp)
        generate(folder, staging)
        compact(staging)
        for path in staging.iterdir():
            path.replace(out / path.name)


def generate(folder, out):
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
    if future and (not scored or not links):
        raise ValueError("No verifiable future slate or missing engine output")
    meta = dict(
        slate="UPCOMING" if future else "NO_FUTURE_GAMES",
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
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--source", type=Path, default=Path("reports/operation"))
    args = parser.parse_args()
    if args.restore:
        restore(args.source, args.restore)
    else:
        publish(out=args.source)
