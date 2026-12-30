"""Prueba piloto de historial individual ESPN. No escribe archivos ni usa NBA Stats."""

import argparse
from collections import Counter
from datetime import date, datetime
import json
import re
import time
import unittest
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


WEB_BASE = (
    "https://site.web.api.espn.com/apis/common/v3/"
    "sports/basketball/nba"
)
SITE_BASE = (
    "https://site.api.espn.com/apis/site/v2/"
    "sports/basketball/nba"
)
TIMEOUT = 30
CUTOFF = date(2026, 12, 29)
ET = ZoneInfo("America/New_York")
CASES = (
    ("Josh Giddey", "4871145", 2022),
    ("Josh Giddey", "4871145", 2024),
    ("Josh Giddey", "4871145", 2025),
    ("Josh Giddey", "4871145", 2027),
    ("LeBron James", "1966", 2004),
    ("LeBron James", "1966", 2018),
    ("LeBron James", "1966", 2027),
)
REFERENCE_EVENT = "401910211"
REFERENCE_PLAYER = "4871145"
REQUIRED = ("PTS", "REB", "AST")

# Referencias externas fijas solo para conciliar muestras cerradas.
# No son una fuente operativa ni un certificado de todos los eventos o DD.
EXPECTED_GAMES = {
    ("4871145", 2022): {
        "REGULAR": (54, "https://www.basketball-reference.com/players/g/giddejo01.html"),
    },
    ("4871145", 2024): {
        "REGULAR": (80, "https://www.basketball-reference.com/players/g/giddejo01.html"),
        "PLAYOFFS": (10, "https://www.statmuse.com/nba/ask/josh-giddey-stats-in-the-2024-playoffs"),
    },
    ("4871145", 2025): {
        "REGULAR": (70, "https://www.basketball.com.au/news/josh-giddey-chicago-bulls-rebuild-tiago-splitter-caleb-wilson"),
    },
    ("1966", 2004): {
        "REGULAR": (79, "https://www.basketball-reference.com/tools/share.fcgi?id=nFXjH"),
    },
    ("1966", 2018): {
        "REGULAR": (82, "https://www.basketball-reference.com/tools/share.fcgi?id=nFXjH"),
        "PLAYOFFS": (22, "https://www.statmuse.com/nba/ask/lebron-james-2018-playoffs-statlines"),
    },
}


def fetch_json(url, params):
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "DD-Engine-Pilot/1.0"},
    )
    with urlopen(request, timeout=TIMEOUT) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError("Respuesta ESPN no es un objeto JSON.")
    return data


def dd_from_stats(labels, values):
    if any(labels.count(field) != 1 for field in REQUIRED):
        raise ValueError(f"Columnas DD ausentes o ambiguas: {labels}")
    if not isinstance(values, list) or len(values) != len(labels):
        raise ValueError("Fila estadistica incompleta.")
    numbers = []
    for field in REQUIRED:
        raw = str(values[labels.index(field)]).strip()
        if not re.fullmatch(r"\d+", raw):
            raise ValueError(f"Valor invalido en {field}.")
        numbers.append(int(raw))
    return int(sum(value >= 10 for value in numbers) >= 2)


def game_date_et(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Fecha de partido ausente.")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Timestamp sin zona horaria.")
    return timestamp.astimezone(ET).date()


def location_from(meta):
    value = str(meta.get("homeAway") or meta.get("atVs") or "").strip().lower()
    if value in ("home", "vs", "vs."):
        return "HOME"
    if value in ("away", "at", "@"):
        return "AWAY"
    raise ValueError(f"Localia no reconocida: {value!r}")


def parse_history(payload, season_end, cutoff=CUTOFF):
    labels = payload.get("labels", [])
    if any(labels.count(field) != 1 for field in REQUIRED):
        raise ValueError(f"Faltan columnas DD: {labels}")
    metadata = payload.get("events")
    types = payload.get("seasonTypes")
    if not isinstance(metadata, dict) or not isinstance(types, list):
        raise ValueError(f"Esquema ESPN inesperado: {sorted(payload)}")

    start = season_end - 1
    expected = re.compile(rf"\b{start}\s*[-–]\s*(?:{season_end}|{season_end % 100:02d})\b")
    records = {}
    skipped = Counter()
    recognized = 0

    for block in types:
        label = str(block.get("displayName") or block.get("name") or "")
        lower = label.lower()
        if any(marker in lower for marker in ("play-in", "play in", "preseason", "all-star", "all star", "exhibition")):
            skipped[f"tipo excluido: {label}"] += 1
            continue
        if "regular season" in lower:
            competition = "REGULAR"
        elif "postseason" in lower or "playoff" in lower:
            competition = "PLAYOFFS"
        else:
            skipped[f"tipo excluido: {label or 'desconocido'}"] += 1
            continue
        if not expected.search(label):
            raise ValueError(
                f"Temporada solicitada {start}-{season_end}, ESPN devolvio {label!r}."
            )
        recognized += 1

        for category in block.get("categories", []):
            for row in category.get("events", []):
                event_id = str(row.get("eventId") or "")
                if not event_id or event_id not in metadata:
                    raise ValueError("Evento sin ID o sin metadatos.")
                meta = metadata[event_id]
                game_date = game_date_et(meta.get("gameDate"))
                if game_date > cutoff:
                    skipped["posterior al corte"] += 1
                    continue
                if not date(start, 7, 1) <= game_date <= date(season_end, 9, 30):
                    raise ValueError(f"Fecha fuera de temporada: {event_id} {game_date}")
                if (row.get("didNotPlay") is True or
                    meta.get("didNotPlay") is True or row.get("played") is False or
                    meta.get("played") is False):
                    skipped["DNP explicito"] += 1
                    continue
                if meta.get("gameProcessed") is False or row.get("gameProcessed") is False:
                    raise ValueError(f"Partido anterior al corte sin procesar: {event_id}")

                # No atribuir play-in a playoffs si ESPN lo identifica.
                notes = " ".join(str(meta.get(key) or "") for key in ("eventNote", "seasonTypeName"))
                if "play-in" in notes.lower() or "play in" in notes.lower():
                    skipped["play-in explicito"] += 1
                    continue

                opponent = meta.get("opponent") or {}
                opponent_id = str(opponent.get("id") or "")
                if not opponent_id:
                    raise ValueError(f"Rival sin ID ESPN: {event_id}")

                record = {
                    "event_id": event_id,
                    "game_date": game_date.isoformat(),
                    "season_type": competition,
                    "opponent_id": opponent_id,
                    "opponent": opponent.get("abbreviation") or opponent.get("displayName"),
                    "location": location_from(meta),
                    "dd": dd_from_stats(labels, row.get("stats")),
                }
                if event_id in records:
                    if record != records[event_id]:
                        raise ValueError(f"Evento duplicado con datos distintos: {event_id}")
                    raise ValueError(f"Evento duplicado: {event_id}")
                records[event_id] = record

    if not recognized or not records:
        raise ValueError("No se recuperaron partidos regulares/playoffs de la temporada solicitada.")
    return sorted(records.values(), key=lambda row: (row["game_date"], row["event_id"])), skipped


def reconcile_game_counts(history, expected):
    observed = Counter(row["season_type"] for row in history)
    for competition, (count, source) in expected.items():
        actual = observed[competition]
        print(f"CONCILIACION {competition}: recuperados={actual} esperados={count} fuente={source}")
        if actual != count:
            raise ValueError(
                f"Cobertura inconsistente {competition}: {actual} != {count}"
            )


def check_reference_boxscore(history):
    match = [row for row in history if row["event_id"] == REFERENCE_EVENT]
    if len(match) != 1:
        raise ValueError("El partido de referencia no aparece una sola vez en el historial.")
    log = match[0]
    if log["game_date"] != CUTOFF.isoformat() or log["location"] != "AWAY" or log["dd"] != 1:
        raise ValueError(f"El historial contradice la referencia CDN: {log}")
    summary = fetch_json(f"{SITE_BASE}/summary", {"event": REFERENCE_EVENT})
    found = []
    for team in summary.get("boxscore", {}).get("players", []):
        for group in team.get("statistics", []):
            labels = group.get("labels", [])
            if not all(field in labels for field in REQUIRED):
                continue
            for athlete in group.get("athletes", []):
                if str(athlete.get("athlete", {}).get("id")) != REFERENCE_PLAYER:
                    continue
                if athlete.get("didNotPlay"):
                    raise ValueError("La referencia ESPN indica DNP.")
                found.append(dd_from_stats(labels, athlete.get("stats")))
    if found != [1]:
        raise ValueError(f"Box Score ESPN no confirma el DD de referencia: {found}")
    print(f"CRUCE CDN + ESPN BOX SCORE + GAME LOG: OK ({REFERENCE_EVENT})")


def run_pilot():
    errors = []
    for name, athlete_id, season_end in CASES:
        print(f"\n=== {name} | ESPN ID {athlete_id} | {season_end - 1}-{season_end} ===", flush=True)
        try:
            data = fetch_json(f"{WEB_BASE}/athletes/{athlete_id}/gamelog", {"season": season_end})
            print("Tipos devueltos:", [
                block.get("displayName") or block.get("name")
                for block in data.get("seasonTypes", [])
            ])
            records, skipped = parse_history(data, season_end)
            print("Primer partido recuperado:", records[0]["game_date"])
            print("Ultimo partido recuperado:", records[-1]["game_date"])
            for competition in ("REGULAR", "PLAYOFFS"):
                subset = [row for row in records if row["season_type"] == competition]
                dd = sum(row["dd"] for row in subset)
                print(f"{competition}: partidos={len(subset)} DD={dd} sin_DD={len(subset) - dd}")
            print("Localia:", dict(Counter(row["location"] for row in records)))
            print("Rivales unicos:", len({row["opponent_id"] for row in records}))
            print("Excluidos:", dict(skipped))
            expected = EXPECTED_GAMES.get((athlete_id, season_end))
            if expected:
                reconcile_game_counts(records, expected)
            else:
                print("CONCILIACION: pendiente (temporada en curso)")
            if athlete_id == REFERENCE_PLAYER and season_end == 2027:
                check_reference_boxscore(records)
            print("MUESTRA: OK (cobertura no certificada)")
        except Exception as error:
            errors.append((name, season_end, str(error)))
            print(f"MUESTRA: ERROR: {error}", flush=True)
        time.sleep(0.5)

    print(f"\nRESULTADO: {len(CASES) - len(errors)}/{len(CASES)} muestras aprobadas")
    for error in errors:
        print("ERROR:", error)
    print("La cobertura completa y los totales oficiales requieren reconciliacion independiente.")
    return 1 if errors else 0


class ParserTests(unittest.TestCase):
    def fixture(self):
        return {
            "labels": ["PTS", "REB", "AST"],
            "events": {
                "a": {"gameDate": "2026-12-30T00:00:00Z", "atVs": "at", "opponent": {"id": "1"}},
                "b": {"gameDate": "2026-12-28T00:00:00Z", "atVs": "vs", "opponent": {"id": "2"}},
            },
            "seasonTypes": [{
                "displayName": "2026-27 Regular Season",
                "categories": [{"events": [
                    {"eventId": "a", "stats": ["15", "11", "12"]},
                    {"eventId": "b", "stats": ["9", "8", "7"]},
                ]}],
            }],
        }

    def test_dd_and_no_dd_timezone(self):
        rows, _ = parse_history(self.fixture(), 2027)
        self.assertEqual([row["dd"] for row in rows], [0, 1])
        self.assertEqual(rows[-1]["game_date"], "2026-12-29")
        self.assertEqual(rows[-1]["location"], "AWAY")

    def test_wrong_season(self):
        with self.assertRaises(ValueError):
            parse_history(self.fixture(), 2025)

    def test_missing_stats(self):
        data = self.fixture()
        data["seasonTypes"][0]["categories"][0]["events"][0]["stats"] = ["15", "", "12"]
        with self.assertRaises(ValueError):
            parse_history(data, 2027)

    def test_playoffs_and_play_in(self):
        data = self.fixture()
        event = {"eventId": "c", "stats": ["10", "10", "0"]}
        data["events"]["c"] = {"gameDate": "2026-12-29", "atVs": "vs", "opponent": {"id": "3"}}
        data["seasonTypes"].append({
            "displayName": "2026-27 Postseason",
            "categories": [{"events": [event]}],
        })
        data["seasonTypes"].append({
            "displayName": "2026-27 Play In Regular Season",
            "categories": [{"events": [{"eventId": "not-in-metadata"}]}],
        })
        rows, skipped = parse_history(data, 2027)
        self.assertEqual(Counter(row["season_type"] for row in rows), {"REGULAR": 2, "PLAYOFFS": 1})
        self.assertEqual(skipped["tipo excluido: 2026-27 Play In Regular Season"], 1)

    def test_reconciliation_rejects_missing_game(self):
        rows, _ = parse_history(self.fixture(), 2027)
        reconcile_game_counts(rows, {"REGULAR": (2, "fixture")})
        with self.assertRaises(ValueError):
            reconcile_game_counts(rows, {"REGULAR": (3, "fixture")})

    def test_duplicates(self):
        data = self.fixture()
        rows = data["seasonTypes"][0]["categories"][0]["events"]
        rows.append(rows[0])
        with self.assertRaises(ValueError):
            parse_history(data, 2027)

    def test_cutoff_and_dnp(self):
        data = self.fixture()
        data["seasonTypes"][0]["categories"][0]["events"][1]["didNotPlay"] = True
        rows, skipped = parse_history(data, 2027)
        self.assertEqual(len(rows), 1)
        self.assertEqual(skipped["DNP explicito"], 1)
        rows, skipped = parse_history(self.fixture(), 2027, date(2026, 12, 28))
        self.assertEqual(len(rows), 1)
        self.assertEqual(skipped["posterior al corte"], 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["test_espn_player_history.py"], verbosity=2)
    else:
        raise SystemExit(run_pilot())
