"""Isolated archive staging; never promotes rows to verified player history."""
import csv
import hashlib
import io
import json
from pathlib import Path


def stage(db, path, *, family, season_end, source_url):
    if family not in ("NBA", "ESPN") or not source_url.startswith("https://"):
        raise ValueError("Invalid source metadata")
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    identity = "player_id" if family == "NBA" else "athlete_id"
    if not {identity, "game_id", "game_date", "season_type"}.issubset(reader.fieldnames or []):
        raise ValueError("Missing identity columns")
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS bulk_archive (
            family TEXT, season_end INTEGER, sha256 TEXT, source_url TEXT NOT NULL,
            PRIMARY KEY(family,season_end,sha256))""")
        db.execute("""CREATE TABLE IF NOT EXISTS bulk_archive_row (
            family TEXT, season_end INTEGER, sha256 TEXT, row_number INTEGER,
            player_id TEXT, game_id TEXT, payload TEXT NOT NULL,
            PRIMARY KEY(family,season_end,sha256,row_number),
            FOREIGN KEY(family,season_end,sha256) REFERENCES bulk_archive(family,season_end,sha256))""")
        db.execute("INSERT OR IGNORE INTO bulk_archive VALUES (?,?,?,?)",
                   (family,season_end,digest,source_url))
        db.executemany("INSERT OR IGNORE INTO bulk_archive_row VALUES (?,?,?,?,?,?,?)",
                       ((family,season_end,digest,i,row.get(identity),row.get("game_id"),
                         json.dumps(row,ensure_ascii=False)) for i,row in enumerate(reader,1)))
        count = db.execute("SELECT COUNT(*) FROM bulk_archive_row WHERE family=? AND season_end=? AND sha256=?",
                           (family,season_end,digest)).fetchone()[0]
    return {"family":family,"season_end":season_end,"sha256":digest,"rows":count,
            "status":"STAGED_UNVERIFIED"}
