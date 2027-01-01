"""Streaming roster report with a compact, separately sortable index."""

import argparse
import csv
import gzip
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from data import rotation
from data.matchup import columns, reader, group
from data.history_store import connect_history
from data.availability import apply_report, capture_snapshot, STATES
from data.decoder_adapter import build_projections
from data.prospective import register, followup, refresh_tip, EAST
from engine.integrated import daily
from engine.daily_scan import latest_snapshot


def detail(row):
    p = row["player"]
    game = p.get("next_game") or {}
    player = p.get("nba_player_id")
    event = game.get("game_id")
    row["sources"] = dict(
        history="effective_player_games",
        sports="sports_dd",
        nba=f"https://www.nba.com/player/{player}" if player else None,
        espn=f"https://www.espn.com/nba/game/_/gameId/{event}" if event else None,
        archive="https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores",
        hoopR="https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_nba_player_boxscores",
    )
    row["scenarios"] = build_projections(p) if game else []
    row["sports_scenarios"] = build_projections(p, sports=True) if game else []
    sporting = (p.get("sports_observed") or {}).get("total / carrera") or {}
    s = row["sports"]
    report = row.get("availability_report", {})
    evidence = report.get("evidence", [])
    primary = max(
        (e for e in evidence if e["source"] == report.get("source")),
        key=lambda e: datetime.fromisoformat(e["published"].replace("Z", "+00:00")),
        default={},
    )
    career = (p.get("observed") or {}).get("total / carrera") or {}
    return dict(
        id=p["player_id"],
        jugador=p["full_name"],
        equipo=p.get("team"),
        rival=p.get("opponent"),
        fecha=game.get("game_date"),
        recinto=game.get("arena"),
        disponibilidad=row["availability"],
        grupo=group(row["availability"]),
        **columns(row.get("matchup")),
        **rotation.columns(
            row.get("rotation", dict(status="UNKNOWN", lineup="UNKNOWN"))
        ),
        fuente_disponibilidad=report.get("source"),
        publicado=primary.get("published"),
        consultado=primary.get("queried"),
        enlace_disponibilidad=primary.get("url"),
        conflicto_disponibilidad=report.get("conflict", False),
        cobertura=p["coverage"],
        corte=p["cutoff"],
        GP=career.get("games"),
        DD=career.get("dd"),
        DD_historico_5=career.get("dd"),
        DD_deportivo_3=sporting.get("dd"),
        DD_deportivo_si_logra=sporting.get("next_dd"),
        alertas_666=" | ".join(
            scope["label"] for scope in row["analysis"].get("alerts_666", [])
        ),
        GP_si_juega=career.get("next_game"),
        DD_si_logra=career.get("next_dd"),
        probabilidad_si_juega=s["probability"],
        modelo=s.get("model_version"),
        estado=s["status"],
        grado=row["grade"],
        avisos=" | ".join(row["warnings"]),
    )


def export(
    db, snapshot, folder, model=None, freeze=False, metadata=None, availability=None
):
    if metadata and freeze:
        raise ValueError("Retrospective metadata cannot be frozen")
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    matchup = reader(db, snapshot)
    rotations = None
    index = []
    new = 0
    schedule = {}
    schedule_errors = {}
    with db, gzip.open(
        folder / "jugadores.jsonl.gz", "wt", encoding="utf8", compresslevel=3
    ) as f:
        for row in daily(db, snapshot, model, metadata):
            if freeze:
                game = row["player"].get("next_game")
                if game and game["game_date"] == datetime.now(EAST).date().isoformat():
                    day = game["game_date"]
                    try:
                        refresh_tip(game, schedule)
                    except (OSError, ValueError, TypeError, KeyError) as exc:
                        # A missing live schedule cannot authorize a same-day freeze.
                        schedule[day] = {}
                        schedule_errors[day] = str(exc)
                        game.pop("scheduled_at", None)
                    if not game.get("scheduled_at"):
                        row["warnings"].append("TIP_UNVERIFIED")
            if rotations is None:
                rotations = rotation.reader(db, snapshot, availability)
            now = datetime.now(EAST)
            if availability is not None:
                apply_report(row, availability, now)
            row["matchup"] = matchup(row["player"])
            row["rotation"] = rotations(row, now)
            index.append(detail(row))
            if freeze:
                new += int(register(db, row))
            print(
                json.dumps(
                    row, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ),
                file=f,
            )
    index.sort(
        key=lambda r: (
            ("disponible", "sin_confirmar", "descartado").index(r["grupo"]),
            r["fecha"] or "9999",
            -(
                r["probabilidad_si_juega"]
                if r["probabilidad_si_juega"] is not None
                else -1
            ),
            r["jugador"],
        )
    )
    with (folder / "jornada.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=index[0])
        writer.writeheader()
        writer.writerows(index)
    summary = dict(
        snapshot=snapshot,
        metadata_observed_at=metadata["observed_at"] if metadata else None,
        cutoff=index[0]["corte"],
        roster=len(index),
        rotation=dict(
            statuses=Counter(r["estado_rotacion"] for r in index),
            lineup=Counter(r["alineacion"] for r in index),
            role_changes=sum(r["cambio_rol"] is True for r in index),
            compared_roles=sum(r["cambio_rol"] is not None for r in index),
            with_teammates_out=sum(bool(r["bajas_verificadas"]) for r in index),
            back_to_back=sum(r["back_to_back"] is True for r in index),
            joint_samples=sum(bool(r["muestras_conjuntas"]) for r in index),
            coverage={
                k: sum(r[k] is not None for r in index)
                for k in (
                    "descanso_dias",
                    "load_minutes_4",
                    "load_minutes_7",
                    "min_media_historica",
                    "min_media_fase",
                )
            },
        ),
        matchup=dict(
            groups=Counter(r["grupo"] for r in index),
            position=sum(bool(r["posicion_ESPN"]) for r in index),
            role=sum(bool(r["rol_inferido"]) for r in index),
            windows={
                key: dict(
                    observed=sum(bool(r[f"overall_games_{key}"]) for r in index),
                    positional=sum(bool(r[f"position_games_{key}"]) for r in index),
                    role=sum(bool(r[f"role_games_{key}"]) for r in index),
                    efficiency=sum(bool(r[f"efficiency_games_{key}"]) for r in index),
                    complete=sum(
                        bool(r[f"events_{key}"])
                        and r[f"overall_games_{key}"]
                        == (r[f"events_{key}"] if key == "season" else int(key))
                        for r in index
                    ),
                )
                for key in ("5", "10", "20", "season")
            },
        ),
        evaluated=sum(r["probabilidad_si_juega"] is not None for r in index),
        coverage=Counter(r["cobertura"] for r in index),
        sports=Counter(r["estado"] for r in index),
        dates=Counter(r["fecha"] for r in index),
        new_frozen=new,
        schedule_errors=schedule_errors,
        prospective=followup(db),
    )
    if availability is not None:
        summary["availability"] = dict(
            statuses={
                status: dict(
                    Counter(
                        r["fuente_disponibilidad"] or "unconfirmed"
                        for r in index
                        if r["disponibilidad"] == status
                    )
                )
                for status in STATES
            },
            verified=sum(bool(r["fuente_disponibilidad"]) for r in index),
            unknown=sum(r["disponibilidad"] == "Unknown" for r in index),
            conflicts=sum(r["conflicto_disponibilidad"] for r in index),
            started=availability["started"],
            nba=availability["bulletin"],
            espn_events=sorted(availability["espn"]),
            errors=availability["errors"],
        )
    (folder / "resumen.json").write_text(json.dumps(summary, indent=2))
    with (folder / "jornada.md").open("w") as f:
        print(f"# Próximo partido por jugador · captura {snapshot}", file=f)
        print(
            f"\nCorte Eastern {summary['cutoff']}. {len(index)} fichas, {summary['evaluated']} estimaciones retrospectivas.",
            file=f,
        )
        print(
            "\nLa probabilidad supone participación. La disponibilidad desconocida no confirma que juegue. El grado numérico es descriptivo. DD histórico usa cinco categorías y el modelo usa PTS, REB y AST. Un guion indica dato pendiente.\n",
            file=f,
        )
        print(
            "Defensa del rival · últimos 10 partidos observados en SQLite. DD totales y REB/AST/PTS por partido de jugadores en actas hoopR. PTS/100 estimados. Posición ESPN y rol inferido. Ver jornada.csv para fechas, denominadores, fuentes y ventanas completas.\n",
            file=f,
        )
        print(
            "Rotación · minutos condicionales y dispersión empírica sin calibrar. Rol inferido, sin quinteto confirmado. La carga refleja minutos observados, sin diagnóstico físico. Bajas indica solo compañeros Out verificados.\n",
            file=f,
        )
        current = None
        for r in index:
            if current != r["grupo"]:
                current = r["grupo"]
                print(f"\n## {current.replace('_',' ').title()}\n", file=f)
                print(
                    "|Fecha|Jugador|Equipo|Rival|Cobertura|DD si juega|Grado|Disponibilidad|Pos.|Rol|GP|DD|REB|AST|PTS|PTS/100|GP eficiencia|Alineación|Min|P10|P90|Descanso|B2B|GP 4d|Min 4d|GP 7d|Min 7d|Bajas|\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---:|---|---|---|---|---|---|---|---|---|---|---|",
                    file=f,
                )
            prob = r["probabilidad_si_juega"]
            cells = [
                r[k] for k in ("fecha", "jugador", "equipo", "rival", "cobertura")
            ] + [
                f"{prob:.1%}" if prob is not None else None,
                r["grado"],
                r["disponibilidad"],
            ]
            cells.extend(
                r[k]
                for k in (
                    "posicion_ESPN",
                    "rol_inferido",
                    "overall_games_10",
                    "overall_dd_10",
                    "overall_reb_per_game_10",
                    "overall_ast_per_game_10",
                    "overall_pts_per_game_10",
                    "estimated_pts_per100_10",
                    "efficiency_games_10",
                    "alineacion",
                    "minutos_si_juega",
                    "min_p10",
                    "min_p90",
                    "descanso_dias",
                    "back_to_back",
                    "load_games_4",
                    "load_minutes_4",
                    "load_games_7",
                    "load_minutes_7",
                    "bajas_verificadas",
                )
            )
            print(
                "|"
                + "|".join(
                    "—" if c is None else f"{c:.2f}" if isinstance(c, float) else str(c)
                    for c in cells
                )
                + "|",
                file=f,
            )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=".career/history.sqlite")
    parser.add_argument("--snapshot")
    parser.add_argument("--out", default="informes/universal")
    parser.add_argument("--model")
    parser.add_argument("--restore")
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--ledger", type=Path)
    args = parser.parse_args()
    model = None
    if args.model:
        from sports_probability.release import Release

        model = Release(args.model)
    with connect_history(args.db) as db:
        if args.restore:
            from data.prospective import restore

            with open(args.restore) as ledger:
                restore(db, ledger)
        if args.ledger:
            from data.prospective import sync_ledger, settle, explicit_results
            from engine.daily import get

            if not args.freeze or args.metadata:
                parser.error(
                    "--ledger requires --freeze without retrospective metadata"
                )
            sync_ledger(db, args.ledger)
            with db:
                settle(db)
                print("ESPN unresolved", explicit_results(db, get))
        snapshot = args.snapshot or latest_snapshot(db)
        print(
            export(
                db,
                snapshot,
                args.out,
                model,
                args.freeze,
                json.loads(args.metadata.read_text()) if args.metadata else None,
                capture_snapshot(db, snapshot) if args.ledger else None,
            )
        )
        if args.ledger:
            print("Ledger additions", sync_ledger(db, args.ledger, write=True))
