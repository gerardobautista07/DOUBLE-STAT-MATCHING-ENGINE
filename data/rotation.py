"""Pregame observations for the report. No model hooks or participation estimates."""

from collections import defaultdict
from datetime import date, timedelta
import json
from statistics import mean, pstdev

from data.availability import apply_report
from data.matchup import role
from data.prospective import pregame
from engine.daily import BASE
from engine.outlook import BOX


def stats(rows):
    minutes = [r["minutes"] for r in rows if r["minutes"] is not None]
    starts = [r["starter"] for r in rows if r["starter"] in (0, 1)]
    return dict(
        games=len(rows),
        minute_records=len(minutes),
        role_records=len(starts),
        minutes=sum(minutes) if minutes else None,
        mean=mean(minutes) if minutes else None,
        sd=pstdev(minutes) if len(minutes) > 1 else None,
        starts=sum(starts) if starts else None,
        reserves=starts.count(0) if starts else None,
    )


def projection(rows, proxy):
    if len(rows) < 5:
        return dict(reason="SHORT_WINDOW")
    if any(not r["minutes"] for r in rows):
        return dict(reason="MISSING_MINUTES")
    weights = []
    for i, r in enumerate(reversed(rows)):
        match = proxy is not None and r["starter"] == int(proxy == "starter")
        weights.append((r["minutes"], 2 ** (-i / 5) * (2 if match else 1)))

    def quantile(q):
        left = q * sum(w for _, w in weights)
        for minutes, weight in sorted(weights):
            left -= weight
            if left <= 0:
                return minutes

    return dict(
        reason=None,
        n=len(rows),
        minutes=quantile(0.5),
        p10=quantile(0.1),
        p90=quantile(0.9),
        method="weighted_empirical_v1",
        conditional_on_playing=True,
        calibrated=False,
    )


def workload(rows, day, cutoff, calendar, reconciled=True):
    # An intervening team game may still be live or absent from yesterday's box scores.
    gap = [
        (cutoff + timedelta(days=i)).isoformat() for i in range(1, (day - cutoff).days)
    ]
    unknown = [d for d in gap if calendar.get(d) is not False]
    last = date.fromisoformat(rows[-1]["day"]) if rows else None
    days = (day - last).days - 1 if last and not unknown and reconciled else None
    out = dict(
        last_played=last.isoformat() if last else None,
        rest_days=days,
        back_to_back=days == 0 if days is not None else None,
        unresolved_dates=unknown,
        calendar_gap={d: calendar.get(d) for d in gap},
        reconciled=reconciled,
    )
    for k in (4, 7):
        start = (day - timedelta(days=k)).isoformat()
        sample = [r for r in rows if start <= r["day"] < day.isoformat()]
        covered = reconciled and bool(rows) and not any(d >= start for d in unknown)
        complete = covered and all(r["minutes"] is not None for r in sample)
        out[str(k)] = dict(
            games=len(sample) if covered else None,
            minutes=sum(r["minutes"] for r in sample) if complete else None,
            observed=stats(sample) if rows else None,
        )
    return out


def history(db, snapshot):
    players = defaultdict(list)
    for (
        pid,
        gid,
        day,
        team,
        season,
        phase,
        sec,
        start,
        pts,
        reb,
        ast,
        source,
    ) in db.execute(
        """
        SELECT espn_player_id,event_id,game_date,team_id,season_end,season_type,
               minutes_seconds,starter,pts,reb,ast,label_source FROM sports_dd
        WHERE game_date < ? ORDER BY game_date,event_id""",
        (snapshot,),
    ):
        players[pid].append(
            dict(
                event=gid,
                day=day,
                team=team,
                season=season,
                phase=phase,
                minutes=sec / 60 if sec and sec > 0 else None,
                starter=start,
                pts=pts,
                reb=reb,
                ast=ast,
                source=source,
            )
        )
    return players


def teammates(roster, p, g, data, now, hist, cutoff):
    if data is None:
        return None
    out = []
    checked = 0
    for mate in roster:
        pid = mate.get("espn_player_id")
        if not pid or pid == p["espn_player_id"]:
            continue
        fixture = mate.get("next_game") or {}
        if any(
            fixture.get(k) != g.get(k)
            for k in (
                "game_id",
                "team_id",
                "opponent_id",
                "game_date",
                "season_type",
                "season_end",
                "location",
            )
        ):
            continue
        # Same schedule revision as the player, including the refreshed start.
        temp = dict(player=dict(mate, next_game=g), warnings=[])
        apply_report(temp, data, now)
        report = temp["availability_report"]
        if report.get("conflict") or report["status"] == "Unknown":
            continue
        checked += 1
        if report["status"] != "Out":
            continue
        prior = [
            r
            for r in hist[pid]
            if r["day"] <= cutoff
            and r["event"] != g["game_id"]
            and r["team"] == g["team_id"]
            and r["season"] == g["season_end"]
            and r["phase"] == g["season_type"]
        ]
        out.append(
            dict(
                id=pid,
                name=mate["full_name"],
                position=mate.get("roster_position"),
                recent=stats(prior[-5:]) if prior else None,
                recent_role=role([r["starter"] for r in prior[-10:]]),
                source=report["source"],
                evidence=report["evidence"],
            )
        )
    return dict(confirmed_statuses=checked, out=out, complete=False)


def reader(db, snapshot, data):
    players = history(db, snapshot)
    teams = defaultdict(list)
    for (raw,) in db.execute(
        "SELECT context FROM dd_snapshot WHERE snapshot=?", (snapshot,)
    ):
        try:
            p = json.loads(raw)
            if isinstance(p, dict) and p.get("espn_team_id"):
                teams[p["espn_team_id"]].append(p)
        except (ValueError, TypeError):
            continue

    def lookup(row, now):
        p = row["player"]
        g = p.get("next_game") or {}
        pid = p.get("espn_player_id")
        ctx = row.get("matchup") or {}
        result = dict(
            status="UNKNOWN",
            lineup="UNKNOWN",
            confirmed_lineup=None,
            estimate=None,
            workload=None,
            teammates=None,
            history_coverage=p.get("coverage"),
            snapshot=snapshot,
            as_of=now.isoformat(),
        )
        if not pid or p.get("identity_status") != "VERIFIED":
            return dict(result, status="UNVERIFIED_IDENTITY")
        if (
            not ctx
            or not g.get("team_id")
            or p.get("espn_team_id") != g["team_id"]
            or not g.get("scheduled_at")
            or not g.get("game_id")
            or not g.get("season_end")
            or not g.get("season_type")
        ):
            return dict(result, status="NO_VERIFIED_FIXTURE")
        cutoff = ctx["cutoff"]
        if not isinstance(g["scheduled_at"], str) or not pregame(
            now, cutoff, g["game_date"], g["scheduled_at"]
        ):
            return dict(result, status="OUTSIDE_PREGAME")
        day = date.fromisoformat(g["game_date"])
        prior = [
            r
            for r in players[pid]
            if r["day"] <= cutoff
            and r["day"] < g["game_date"]
            and r["event"] != g["game_id"]
        ]
        if len({r["event"] for r in prior}) != len(prior):
            return dict(result, status="DUPLICATE_GAME")
        season = [
            r
            for r in prior
            if r["season"] == g["season_end"] and r["phase"] == g["season_type"]
        ]
        current = [r for r in season if r["team"] == g["team_id"]][-20:]
        proxy = ctx.get("inferred_role")
        recent = role([r["starter"] for r in season[-10:]])
        earlier = role([r["starter"] for r in season[-20:-10]])
        changed = earlier != recent if earlier and recent else None
        if recent != proxy:
            proxy = None
        out = row["availability"] == "Out"
        estimate = dict(reason="OUT") if out else projection(current, proxy)
        result.update(
            status=estimate["reason"] or "ESTIMATED",
            estimate=estimate,
            cutoff=cutoff,
            lineup="OUT" if out else "INFERRED" if proxy else "UNKNOWN",
            inferred_role=proxy if not out else None,
            previous_role=earlier,
            recent_role=recent,
            role_change=changed,
            career_observed=stats(prior) if prior else None,
            season=stats(season) if season else None,
            recent={
                str(n): stats(season[-n:]) if season else None for n in (5, 10, 20)
            },
            team_window=stats(current) if current else None,
            workload=workload(
                prior,
                day,
                date.fromisoformat(cutoff),
                p.get("rotation_calendar") or {},
                p.get("coverage") in ("CERTIFIED", "COUNT_RECONCILED"),
            ),
            teammates=teammates(teams[g["team_id"]], p, g, data, now, players, cutoff),
            sources=dict(
                history="SQLite sports_dd",
                box=BOX.format(g["season_end"]),
                schedule=BASE + "/scoreboard?dates=" + day.strftime("%Y%m%d"),
                availability="availability_report",
            ),
            joint_samples=current,
            joint_inputs_complete=bool(
                not estimate["reason"]
                and all(None not in (r["pts"], r["reb"], r["ast"]) for r in current)
            ),
            limitations=[
                "OBSERVED_LOAD_ONLY",
                "NO_CONFIRMED_LINEUP",
                "UNCALIBRATED",
                "NO_MINUTE_REDISTRIBUTION",
            ],
        )
        return result

    return lookup


def columns(x):
    est = x.get("estimate") or {}
    season = x.get("season") or {}
    career = x.get("career_observed") or {}
    load = x.get("workload") or {}
    mates = x.get("teammates")
    result = dict(
        estado_rotacion=x["status"],
        alineacion=x["lineup"],
        rol_prepartido=x.get("inferred_role"),
        rol_anterior=x.get("previous_role"),
        cambio_rol=x.get("role_change"),
        minutos_si_juega=est.get("minutes"),
        min_p10=est.get("p10"),
        min_p90=est.get("p90"),
        muestra_minutos=est.get("n"),
        fecha_ultima_aparicion=load.get("last_played"),
        descanso_dias=load.get("rest_days"),
        back_to_back=load.get("back_to_back"),
        fechas_pendientes=" | ".join(load.get("unresolved_dates", [])),
        min_media_historica=career.get("mean"),
        min_historicos_con_dato=career.get("minute_records"),
        min_media_fase=season.get("mean"),
        min_sd_fase=season.get("sd"),
        titularidades_fase=season.get("starts"),
        suplencias_fase=season.get("reserves"),
        bajas_verificadas=(
            len(mates["out"]) if mates and mates["confirmed_statuses"] else None
        ),
        bajas_titulares_inferidos=(
            sum(m["recent_role"] == "starter" for m in mates["out"])
            if mates and mates["out"]
            else None
        ),
        companeros_out=" | ".join(m["name"] for m in mates["out"]) if mates else None,
        fuente_rotacion=(x.get("sources") or {}).get("box"),
        fuente_calendario=(x.get("sources") or {}).get("schedule"),
        muestras_conjuntas=x.get("joint_inputs_complete"),
    )
    for n in ("5", "10", "20"):
        bucket = x.get("recent", {}).get(n) or {}
        for k in ("games", "minute_records", "mean", "sd", "starts", "reserves"):
            result[f"rotation_{k}_{n}"] = bucket.get(k)
    for n in ("4", "7"):
        for k in ("games", "minutes"):
            result[f"load_{k}_{n}"] = load.get(n, {}).get(k)
    return result
