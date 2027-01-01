"""Read-only paired evaluation of frozen DD forecasts. Protocol 41c4634."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
import numpy as np

from data.prospective import EAST, capture_start, latest_change, pregame, sync_ledger
from data.history_batch import event_context
from engine.daily import BASE, get

REGISTERED = datetime.fromisoformat("2027-01-01T01:49:21+00:00")
MINIMUM_DAYS = 80
FIRST = "2027-01-01"
MODEL = "2026-12-30/xgboost_sigmoid"
METRICS = ("log_loss", "brier", "ece")
ROOT = Path("reports/weekly")


def stats(samples):
    """Each row is day, player, event, label, model probability, reference."""
    dates = sorted({r[0] for r in samples})
    n = len(samples)
    out = dict(
        n=n,
        days=len(dates),
        dates=dates,
        players=len({r[1] for r in samples}),
        games=len({r[2] for r in samples}),
        dd=sum(r[3] for r in samples),
        model=None,
        reference=None,
        improvement=None,
        by_day=None,
        blocks7=None,
    )
    if not samples:
        return out
    y, m, b = np.array([r[3:] for r in samples], dtype=float).T
    ix = np.searchsorted(dates, [r[0] for r in samples])

    # Sufficient sums by date, including signed calibration residuals per bin.
    def parts(p):
        clip = np.clip(p, 1e-6, 1 - 1e-6)
        ll = -y * np.log(clip) - (1 - y) * np.log1p(-clip)
        bins = np.minimum((p * 10).astype(int), 9)
        detail = []
        for i in range(10):
            mask = bins == i
            if mask.any():
                detail.append(
                    dict(
                        bin=i,
                        n=int(mask.sum()),
                        dd=int(y[mask].sum()),
                        mean=float(p[mask].mean()),
                        observed=float(y[mask].mean()),
                        log_loss=float(ll[mask].mean()),
                        brier=float(((p - y)[mask] ** 2).mean()),
                    )
                )
        return (
            np.column_stack([ll, (p - y) ** 2, np.eye(10)[bins] * (p - y)[:, None]]),
            detail,
        )

    a, ra = parts(m)
    c, rc = parts(b)
    totals = np.zeros((len(dates), 25))
    np.add.at(totals, ix, np.column_stack((np.ones(n), a, c)))

    def reduce(rows):
        def score(v):
            return (
                np.column_stack((v[:, :2], np.abs(v[:, 2:]).sum(axis=1))) / rows[:, 0:1]
            )

        return score(rows[:, 1:13]), score(rows[:, 13:])

    def fields(values):
        return dict(zip(METRICS, map(float, values)))

    model, ref = reduce(totals.sum(axis=0, keepdims=True))
    out.update(
        model=dict(fields(model[0]), ranges=ra),
        reference=dict(fields(ref[0]), ranges=rc),
        improvement=fields((ref - model)[0]),
    )
    d = len(dates)
    for key, k in (("by_day", 1), ("blocks7", 7)):
        if d <= k:
            continue
        rng = np.random.Generator(np.random.PCG64(42))
        starts = rng.integers(d, size=(5000, (d + k - 1) // k))
        indices = ((starts[:, :, None] + np.arange(k)) % d).reshape(5000, -1)[:, :d]
        diffs = []
        for batch in np.array_split(indices, 50):
            ma, ba = reduce(totals[batch].sum(axis=1))
            diffs.append(ba - ma)
        ci = np.percentile(np.vstack(diffs), [2.5, 97.5], axis=0, method="linear")
        out[key] = dict(zip(METRICS, ci.T.tolist()))
    return out


def decision(primary, closed):
    if primary["days"] < MINIMUM_DAYS or not closed:
        return "INCONCLUSA"
    if primary["improvement"]["log_loss"] >= 0.001 and all(
        primary[k]["log_loss"][0] > 0 for k in ("by_day", "blocks7")
    ):
        return "SUPERIORIDAD_DEMOSTRADA"
    return "SIN_SUPERIORIDAD_DEMOSTRADA"


def pair(payload):
    sport = payload["sports"]
    p = sport.get("probability")
    if p is None:
        return "abstention", None
    if (
        sport.get("model_version") != MODEL
        or sport.get("status") != "RETROSPECTIVE_MODEL"
        or sport.get("conditional_on_playing") is not True
        or type(p) not in (int, float)
        or not 0 <= p <= 1
    ):
        return "invalid_model", None
    k, n = sport.get("dd"), sport.get("games")
    if type(n) != int or n <= 0 or type(k) != int or not 0 <= k <= n:
        return "missing_history", None
    base = (k + 1) / (n + 2)
    if sport.get("baseline_probability") != base:
        return "history_conflict", None
    return "paired", (p, base)


def read_starts(db, cache, fetch=None):
    """Cache only verified opening timestamps. Operate on an ephemeral ledger."""
    errors = {}
    for event, day, raw in db.execute(
        """SELECT r.event,r.day,f.payload FROM dd_results r
      JOIN frozen_dd f USING(player,event) WHERE r.status='PLAYED'
      AND json_extract(f.payload,'$.season')=2027 AND json_extract(f.payload,'$.competition')='REGULAR' GROUP BY r.event,r.day ORDER BY r.event"""
    ).fetchall():
        saved = db.execute(
            "SELECT day,start FROM dd_starts WHERE event=?", (event,)
        ).fetchone()
        if saved:
            if saved[0] != day:
                errors[event] = "Conflicting start date"
            continue
        try:
            p = json.loads(raw)
            url = BASE + "/summary?event=" + event
            if p.get("season") != 2027 or p.get("competition") != "REGULAR":
                continue
            if event not in cache:
                if fetch is None:
                    raise ValueError("Sin inicio conservado")
                box = fetch(url)
                ctx = event_context(box["header"])
                if (
                    not ctx
                    or ctx["event_id"] != event
                    or ctx["game_date"] != day
                    or set(ctx["sides"].values()) != {p["team"], p["opponent"]}
                    or ctx["season_end"] != 2027
                    or ctx["season_type"] != "REGULAR"
                    or (
                        p.get("location")
                        and ctx["sides"].get(p["location"]) != p["team"]
                    )
                ):
                    raise ValueError("Evento incompatible")
                now = datetime.now(EAST)
                # ESPN uses both spellings for the opening jump.
                for play in box.get("plays") or []:
                    if play.get("type", {}).get("text") == "Jumpball":
                        play["type"]["text"] = "Jump Ball"
                capture_start(db, box, event, day, url, now)
                stamp = db.execute(
                    "SELECT start FROM dd_starts WHERE event=?", (event,)
                ).fetchone()
                if not stamp:
                    raise ValueError("Sin hora efectiva")
                cache[event] = dict(
                    day=day,
                    start=stamp[0],
                    source=url,
                    checked=now.isoformat(),
                    teams=sorted(ctx["sides"].values()),
                )
            else:
                from data.prospective import record_start

                e = cache[event]
                if (
                    e["day"] != day
                    or e["source"] != url
                    or e["teams"] != sorted([p["team"], p["opponent"]])
                ):
                    raise ValueError("Inicio incompatible")
                record_start(
                    db,
                    event,
                    day,
                    e["start"],
                    url,
                    datetime.fromisoformat(e["checked"]),
                )
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
            errors[event] = str(exc)[:180]
    return errors


def select(candidates, day, start, lower=None):
    eligible = []
    for created, p in candidates:
        ts = datetime.fromisoformat(created)
        if (start and ts >= start) or (lower and ts < lower):
            continue
        if pregame(ts.astimezone(EAST), p["cutoff"], day, p.get("tip")):
            eligible.append((ts, p))
    return max(reversed(eligible), key=lambda r: r[0], default=None)


def evaluate(db, as_of, closed=False):
    end = date.fromisoformat(as_of)
    begin = (end - timedelta(days=6)).isoformat()
    rev = defaultdict(list)
    for pid, gid, day, created, raw in db.execute(
        "SELECT * FROM dd_revisions ORDER BY rowid"
    ):
        rev[pid, gid, day].append((created, json.loads(raw)))
    groups = ("historical", "prospective", "week_historical", "week_prospective")
    modes = ("primary", "secondary", "rescheduled")
    rows = {(g, m): [] for g in groups for m in modes}
    counts = {g: Counter() for g in groups}
    grades = {g: Counter() for g in groups}
    inventory = Counter()
    for (
        pid,
        gid,
        day,
        created,
        raw,
        result_day,
        recorded,
        status,
        y,
        startday,
        stamp,
    ) in db.execute(
        """
        SELECT f.player,f.event,f.day,f.created,f.payload,r.day,r.recorded,r.status,r.sports_dd,a.day,a.start
        FROM frozen_dd f LEFT JOIN dd_results r USING(player,event) LEFT JOIN dd_starts a USING(event)
        ORDER BY f.day,f.event,f.player"""
    ):
        p = json.loads(raw)
        if p.get("season") is None or not p.get("competition"):
            inventory["legacy_without_phase"] += 1
            continue
        if (p["season"], p["competition"]) != (2027, "REGULAR"):
            inventory["other_competition"] += 1
            continue
        change = latest_change(db, gid)
        effective = result_day or (change and change[1]) or day
        known = bool(recorded and datetime.fromisoformat(recorded) <= REGISTERED)
        group = "historical" if known or effective < FIRST else "prospective"
        targets = [group]
        if begin <= effective <= as_of:
            targets.append("week_" + group)

        def count(k):
            for g in targets:
                counts[g][k] += 1

        count("registered")
        if p["sports"].get("probability") is None:
            count("original_abstentions")
        for g in targets:
            grades[g][p.get("grade") or "unclassified"] += 1
        if change and change[0] in ("POSTPONED", "CANCELLED"):
            count(change[0].lower())
            continue
        if not status:
            count("pending")
            continue
        if status == "DNP":
            count("dnp")
            continue
        count("played")
        if y:
            count("dd_observed")
        if effective != (change[1] if change else day) or (
            stamp and startday != effective
        ):
            count("date_conflict")
            continue
        start = datetime.fromisoformat(stamp) if stamp else None
        if not start:
            count("missing_start")
        original = [(created, p)] if day == effective else []
        candidates = original + rev[pid, gid, effective]
        for mode in (("rescheduled",) if change else ("primary", "secondary")):
            if not start and (group == "prospective" or mode != "primary"):
                continue
            chosen = select(
                original if mode == "primary" else candidates,
                effective,
                start,
                datetime.fromisoformat(change[2]) if change else None,
            )
            if not chosen:
                count(mode + "_no_valid_capture")
                continue
            selected = chosen[1]
            if (selected.get("season"), selected.get("competition")) != (
                2027,
                "REGULAR",
            ) or (selected.get("team"), selected.get("opponent")) != (
                p.get("team"),
                p.get("opponent"),
            ):
                count(mode + "_fixture_mismatch")
                continue
            reason, values = pair(selected)
            count(mode + "_" + reason)
            if values:
                for g in targets:
                    rows[g, mode].append((effective, pid, gid, y, *values))
    result = {
        g: dict(
            counts=counts[g],
            primary_coverage=(
                len(rows[g, "primary"]) / counts[g]["played"]
                if counts[g]["played"]
                else None
            ),
            **{m: stats(rows[g, m]) for m in modes},
        )
        for g in groups
    }
    c = counts["prospective"]
    ready = closed and not any(
        c[k] for k in ("pending", "postponed", "date_conflict", "missing_start")
    )
    return dict(
        protocol="41c4634",
        registered=REGISTERED.isoformat(),
        week=[begin, as_of],
        excluded=inventory,
        groups=result,
        numerical_grades=grades,
        minimum_days=MINIMUM_DAYS,
        amendment="8f7325a",
        original_target_reached=result["prospective"]["primary"]["days"] >= 90,
        closed=closed,
        decision=decision(result["prospective"]["primary"], ready),
    )


def render(report):
    c = report["groups"]["prospective"]
    days = c["primary"]["days"]
    inv = report["ledger"]
    lines = [
        "# DD · seguimiento semanal",
        f"Fuente de la captura {report['source_commit']}. Protocolo 41c4634. Registro {report['registered']}.",
        f"**{report['decision']} · {days}/{MINIMUM_DAYS} jornadas prospectivas evaluables.** Enmienda 8f7325a. Objetivo original de 90 alcanzado = {'sí' if report['original_target_reached'] else 'no'}. Temporada regular 2026-27. La tabla acumulada incluye el ledger completo de la captura. La semana cerrada va de {report['week'][0]} a {report['week'][1]} en Nueva York.",
        f"{inv['originals']} originales, {inv['revisions']} revisiones, {inv['results']} resultados y {inv['pending']} pendientes. {inv['abstentions']} originales sin probabilidad. Se excluyen {report['excluded'].get('legacy_without_phase',0)} originales sin fase o temporada y {report['excluded'].get('other_competition',0)} de otras competiciones.",
        "## Motor deportivo",
        "DD condicionado a participar. Referencia individual (DD + 1) / (partidos + 2). Menor pérdida es mejor. Diferencia positiva favorece al modelo. Los casos históricos son descriptivos y no aportan jornadas al objetivo.",
    ]

    def fmt(value):
        return "—" if value is None else f"{value:.6f}"

    for key, title in (
        ("prospective", "Acumulado prospectivo"),
        ("historical", "Histórico separado"),
        ("week_prospective", "Semana · prospectiva"),
        ("week_historical", "Semana · histórica"),
    ):
        section = report["groups"][key]
        count = Counter(section["counts"])
        lines.extend(
            [
                f"### {title}",
                f"{count['registered']} originales, {count['played']} participaciones y {count['dd_observed']} DD observados. {count['pending']} pendientes, {count['dnp']} DNP, {count['cancelled']} cancelados y {count['postponed']} aplazados. {count['missing_start']} participaciones sin inicio efectivo verificado. {count['date_conflict']} discrepancias de fecha.",
                f"Cobertura primaria de {count['primary_paired']} pares entre {count['played']} participaciones. {count['original_abstentions']} abstenciones originales en el grupo, {count['primary_abstention']} en la selección primaria y {count['secondary_abstention']} en la secundaria. Historial ausente o en conflicto en {count['primary_missing_history']+count['primary_history_conflict']} selecciones primarias.",
            ]
        )
        for mode, label in [
            ("primary", "Original"),
            ("secondary", "Última captura válida"),
            ("rescheduled", "Reprogramados"),
        ]:
            s = section[mode]
            lines.append(
                f"**{label}** · {s['n']} pares, {s['days']} jornadas, {s['games']} partidos, {s['players']} jugadores y {s['dd']} DD."
            )
            if not s["n"]:
                continue
            lines.append(
                "|Método|Log Loss|Brier|ECE|\n|---|---:|---:|---:|\n"
                + "\n".join(
                    "|" + name + "|" + "|".join(fmt(s[field][k]) for k in METRICS) + "|"
                    for field, name in (
                        ("model", "Modelo"),
                        ("reference", "Referencia"),
                        ("improvement", "Referencia menos modelo"),
                    )
                )
            )
            for field, name in (
                ("by_day", "jornadas"),
                ("blocks7", "bloques de siete"),
            ):
                ci = s[field]
                lines.append(
                    f"IC 95 % de diferencias por {name} · "
                    + (
                        "muestra insuficiente."
                        if not ci
                        else " · ".join(
                            f"{k} [{fmt(ci[k][0])}, {fmt(ci[k][1])}]" for k in METRICS
                        )
                    )
                )
            lines.append(
                "|Rango del modelo|N|DD|Media estimada|Frecuencia|Log Loss|Brier|\n|---|---:|---:|---:|---:|---:|---:|\n"
                + "\n".join(
                    f"|{v['bin']*10}–{10*v['bin']+10} %|{v['n']}|{v['dd']}|"
                    + "|".join(
                        fmt(v[k]) for k in ("mean", "observed", "log_loss", "brier")
                    )
                    + "|"
                    for v in s["model"]["ranges"]
                )
            )
    source = report["sources"]
    lines.extend(
        [
            "## Fuentes y disponibilidad",
            f"{source['incident_count']} incidencias del ledger, {source['schedule_changes']} cambios de calendario, {len(source['start_errors'])} encuentros sin inicio verificado. Errores de la captura operativa del {source['snapshot']} en {len(source['history_errors'])} fuentes históricas, {len(source['availability_errors'])} consultas de disponibilidad y {len(source['schedule_errors'])} consultas de calendario.",
            "Última plantilla · "
            + " · ".join(f"{s} {n}" for s, n in source["availability"].items())
            + f". Conflictos {source['conflicts']}. El parte no equivale a participación.",
            "## Motor numerológico-gemátrico",
            "Distribución descriptiva de grados originales. Sin puntuación predictiva, ajuste deportivo ni selección de casos.",
            "Histórico · " + str(dict(report["numerical_grades"]["historical"])),
            "Prospectivo · " + str(dict(report["numerical_grades"]["prospective"])),
            "[Datos, intervalos, exclusiones e incidencias](weekly.json) · [Inicio efectivo por evento](starts.json) · [Protocolo](../H2.4.1-B-protocol.md)",
        ]
    )
    return "\n\n".join(lines) + "\n"


def write(path, value):
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        + "\n"
    )


def generate(root, as_of, commit, refresh=False):
    root.mkdir(parents=True, exist_ok=True)
    starts = root / "starts.json"
    cache = json.loads(starts.read_text()) if starts.exists() else {}
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=ON")
    ledger = Path("reports/ledger")
    if sync_ledger(db, ledger) != 0:
        raise ValueError("Unexpected ledger additions")
    errors = read_starts(db, cache, get if refresh else None)
    if refresh:
        write(starts, cache)
        write(root / "start_errors.json", errors)
    elif (root / "start_errors.json").exists():
        errors.update(json.loads((root / "start_errors.json").read_text()))
    operation = Path("reports/operation")
    summary = json.loads((operation / "resumen.json").read_text())
    coverage = json.loads((operation / "cobertura.json").read_text())
    a = summary["availability"]
    inv = dict(
        originals=db.execute("SELECT count(*) FROM frozen_dd").fetchone()[0],
        revisions=db.execute("SELECT count(*) FROM dd_revisions").fetchone()[0],
        results=db.execute("SELECT count(*) FROM dd_results").fetchone()[0],
        abstentions=db.execute(
            "SELECT count(*) FROM frozen_dd WHERE json_extract(payload,'$.sports.probability') IS NULL"
        ).fetchone()[0],
    )
    inv["pending"] = db.execute(
        """SELECT count(*) FROM frozen_dd f LEFT JOIN dd_results r USING(player,event)
        WHERE r.status IS NULL AND NOT EXISTS(SELECT 1 FROM dd_schedule s WHERE s.event=f.event AND s.state='CANCELLED')"""
    ).fetchone()[0]
    confirmation = root / "season_close.json"
    close = json.loads(confirmation.read_text()) if confirmation.exists() else None
    if close is not None and not (
        close.get("season") == 2027
        and close.get("phase") == "REGULAR"
        and close.get("source", "").startswith("https://www.nba.com/")
        and FIRST <= close["last_day"] <= as_of
        and close["last_day"]
        >= (
            db.execute(
                """SELECT max(r.day) FROM dd_results r JOIN frozen_dd f USING(player,event)
        WHERE json_extract(f.payload,'$.season')=2027 AND json_extract(f.payload,'$.competition')='REGULAR'"""
            ).fetchone()[0]
            or FIRST
        )
    ):
        raise ValueError("Invalid season close evidence")
    report = evaluate(db, as_of, bool(close))
    inv["dnp"] = db.execute(
        "SELECT count(*) FROM dd_results WHERE status='DNP'"
    ).fetchone()[0]
    inv["played"] = inv["results"] - inv["dnp"]
    inv["observed_dd"] = db.execute(
        "SELECT sum(sports_dd) FROM dd_results WHERE status='PLAYED'"
    ).fetchone()[0]
    report.update(
        source_commit=commit,
        ledger=inv,
        closure=close,
        ledger_files={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(ledger.glob("*.jsonl*"))
        },
        sources=dict(
            snapshot=summary["snapshot"],
            availability={s: sum(v.values()) for s, v in a["statuses"].items()},
            conflicts=a["conflicts"],
            availability_errors=a["errors"],
            history_errors=coverage["source_errors"],
            schedule_errors=summary["schedule_errors"],
            start_errors=errors,
            incident_count=db.execute("SELECT count(*) FROM dd_incidents").fetchone()[
                0
            ],
            schedule_changes=db.execute("SELECT count(*) FROM dd_schedule").fetchone()[
                0
            ],
        ),
    )
    db.close()
    write(root / "weekly.json", report)
    (root / "weekly.md").write_text(render(report))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--commit")

    args = parser.parse_args()
    if args.refresh:
        if not args.commit:
            parser.error("--refresh requires --commit")
        through = (datetime.now(EAST).date() - timedelta(days=1)).isoformat()
        commit = args.commit
    else:
        old = json.loads((ROOT / "weekly.json").read_text())
        through = old["week"][1]
        commit = old["source_commit"]
    if not args.refresh:
        current = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path("reports/ledger").glob("*.jsonl*"))
        }
        if current != old["ledger_files"]:
            parser.error(
                "Ledger changed. Replay the report commit or run --refresh for a new capture."
            )
    print(generate(ROOT, through, commit, args.refresh)["decision"])
