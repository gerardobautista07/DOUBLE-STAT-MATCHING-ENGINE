"""Read-only audit of NBA and ESPN season archives."""
import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path


def audit(path, family):
    if family not in ("NBA", "ESPN"):
        raise ValueError("Unknown source")
    nba = family == "NBA"
    identity = "player_id" if nba else "athlete_id"
    stats = ("pts", "reb", "ast") if nba else ("points", "rebounds", "assists")
    counts, competitions, seen, dates = Counter(), Counter(), set(), []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {identity, "game_id", "game_date", "season_type", *stats}
        if not nba:
            required.add("did_not_play")
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Missing required columns")
        for row in reader:
            counts["raw"] += 1
            competitions[row["season_type"]] += 1
            if not nba:
                dnp = row["did_not_play"].strip().lower()
                if dnp in ("true", "1", "t"):
                    counts["dnp"] += 1
                    continue
                if dnp not in ("false", "0", "f"):
                    counts["unknown_participation"] += 1
                    continue
            try:
                key = (row[identity].strip(), row["game_id"].strip())
                if not all(x.isdigit() for x in key):
                    raise ValueError("Invalid identity")
                day = date.fromisoformat(row["game_date"][:10])
                values = [Decimal(row[k]) for k in stats]
                if any(not v.is_finite() or v < 0 or v != v.to_integral_value() for v in values):
                    raise ValueError("Invalid statistics")
            except (ValueError, ArithmeticError, TypeError):
                counts["invalid"] += 1
                continue
            if key in seen:
                counts["duplicate"] += 1
                continue
            seen.add(key)
            dates.append(day)
            counts["candidate"] += 1
            counts["candidate_dd"] += int(sum(v >= 10 for v in values) >= 2)
    return {"family":family,"counts":dict(counts),"raw_competitions":dict(competitions),
            "first_date":str(min(dates)) if dates else None,
            "last_date":str(max(dates)) if dates else None,
            "season_complete":False,"status":"AUDITED_NOT_CERTIFIED"}
