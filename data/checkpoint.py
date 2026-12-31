"""Publish a consistent SQLite backup and restore only a verified, complete copy."""

import hashlib
import json
import lzma
import os
from pathlib import Path
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
from contextlib import closing


def inspect(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("SQLite integrity failure")
        snapshot = db.execute("SELECT max(snapshot) FROM dd_snapshot").fetchone()[0]
        teams, players = db.execute(
            """SELECT count(distinct espn_team_id),count(*) FROM active_inventory
            WHERE snapshot_date=?""",
            (snapshot,),
        ).fetchone()
        counts = {
            t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in ("player_games", "sports_game_stats", "frozen_dd")
        }
        if (
            teams != 30
            or players
            != db.execute(
                "SELECT count(*) FROM dd_snapshot WHERE snapshot=?", (snapshot,)
            ).fetchone()[0]
            or not all(counts.values())
        ):
            raise ValueError("Incomplete historical checkpoint")
        return dict(snapshot=snapshot, teams=teams, players=players, **counts)


def pack(db_path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        copy = Path(tmp) / "history.sqlite"
        with closing(
            sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
        ) as source:
            with closing(sqlite3.connect(copy)) as target:
                source.backup(target)
                target.execute("PRAGMA journal_mode=DELETE")
                target.execute("VACUUM")
        meta = inspect(copy)
        blob = Path(tmp) / "history.sqlite.xz"
        with copy.open("rb") as inp, lzma.open(blob, "wb", preset=3) as out:
            shutil.copyfileobj(inp, out)
        with blob.open("rb") as inp:
            meta["sha256"] = hashlib.file_digest(inp, "sha256").hexdigest()
        meta["bytes"] = copy.stat().st_size
        blob.replace(folder / blob.name)
        (folder / "history.json").write_text(json.dumps(meta, indent=2) + "\n")
        return meta


def restore(db_path, folder):
    if any(
        Path(str(db_path) + suffix).exists()
        for suffix in ("", "-wal", "-shm", "-journal")
    ):
        raise FileExistsError("Refusing to overwrite SQLite or its journal")
    meta = json.loads((folder / "history.json").read_text())
    blob = folder / "history.sqlite.xz"
    with blob.open("rb") as inp:
        if hashlib.file_digest(inp, "sha256").hexdigest() != meta["sha256"]:
            raise ValueError("Checkpoint checksum mismatch")
    db_path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=db_path.parent) as tmp:
        copy = Path(tmp) / db_path.name
        with lzma.open(blob, "rb") as inp, copy.open("xb") as out:
            shutil.copyfileobj(inp, out)
        if copy.stat().st_size != meta["bytes"] or inspect(copy) != {
            k: v for k, v in meta.items() if k not in ("bytes", "sha256")
        }:
            raise ValueError("Checkpoint metadata mismatch")
        os.link(copy, db_path)
    return meta


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    print(
        {"pack": pack, "restore": restore}[mode](
            Path(".career/history.sqlite"), Path(folder)
        )
    )
