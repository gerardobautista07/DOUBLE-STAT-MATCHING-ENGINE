"""ODDS.1. Manual aggregate diagnostics only. No pricing data leaves memory."""

from collections import Counter
from datetime import datetime, timezone
import gzip
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://api.prop-line.com/v1/sports/basketball_nba/"
MARKET = "player_double_double"
BULK = "odds?markets=" + MARKET


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_api(path):
    if path not in ("events", BULK):
        raise ValueError("unexpected route")
    key = os.environ.get("PROPLINE_API_KEY", "").strip()
    if not key:
        raise RuntimeError("missing credential")
    req = Request(
        BASE + path,
        headers={
            "X-API-Key": key,
            "Accept-Encoding": "gzip",
            "Accept": "application/json",
        },
    )
    with build_opener(NoRedirect).open(req, timeout=25) as response:
        data = response.read()
        quota = {
            k: int(response.headers[k])
            for k in (
                "X-Daily-Limit",
                "X-Daily-Used",
                "X-Daily-Remaining",
                "X-Daily-Reset",
            )
            if (response.headers.get(k) or "").isdigit()
        }
        print(
            "HTTP",
            response.status,
            path,
            datetime.now(timezone.utc).isoformat(),
            "bytes",
            len(data),
            json.dumps(quota),
            flush=True,
        )
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        result = json.loads(data)
        if not isinstance(result, list):
            raise ValueError("unexpected schema")
        return result


def selections(events):
    for event in events:
        for book in event.get("bookmakers") or []:
            key = book.get("key", "")
            if not re.fullmatch("[a-z0-9_-]{1,50}", key):
                raise ValueError("unknown bookmaker format")
            for market in book.get("markets") or []:
                if market["key"] == MARKET:
                    for outcome in market["outcomes"]:
                        yield event, key, market, outcome


def shape(events):
    books = Counter()
    fields = Counter()
    for game, key, market, item in selections(events):
        books[key] += 1
        name = item.get("name", "").lower()
        fields[
            (
                name
                if name in ("yes", "no", "over", "under")
                else (
                    "player"
                    if name and name == (item.get("description") or "").lower()
                    else "other"
                )
            )
        ] += 1
        for k in (
            "player_team",
            "player_id",
            "price",
            "price_decimal",
            "point",
            "last_seen_at",
            "book_updated_at",
        ):
            if item.get(k) is not None:
                fields[k] += 1
    print("bulk", len(events), json.dumps(books), json.dumps(fields))


if __name__ == "__main__":
    try:
        shape(read_api(BULK))
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code}") from None
    except Exception as exc:
        raise SystemExit(type(exc).__name__) from None
