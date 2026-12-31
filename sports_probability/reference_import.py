"""Offline reference snapshots; provenance is recorded, not automatically certified."""
import hashlib
import json
from datetime import date
from pathlib import Path
from sports_probability.nba_reference import season_gp


def read_reference(path, *, nba_player_id, season_end, season_type, cutoff):
    raw = Path(path).read_bytes()
    snapshot = json.loads(raw)
    if snapshot.get("source") != "https://stats.nba.com/stats/playercareerstats":
        raise ValueError("Unexpected reference source")
    if str(snapshot.get("nba_player_id")) != str(nba_player_id):
        raise ValueError("Snapshot identity mismatch")
    retrieved = date.fromisoformat(snapshot["retrieved_date"])
    if retrieved < cutoff:
        raise ValueError("Snapshot predates requested cutoff")
    result = season_gp(snapshot["payload"],nba_player_id=nba_player_id,
                       season_end=season_end,season_type=season_type,cutoff=cutoff)
    if result is None:
        return None
    return dict(result, snapshot_sha256=hashlib.sha256(raw).hexdigest(),
                retrieved_date=str(retrieved), provenance_verified=False,
                status="PENDING_PROVENANCE_REVIEW")
