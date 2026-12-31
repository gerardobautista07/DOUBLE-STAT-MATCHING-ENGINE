from datetime import date

from engine.daily import history
from engine.outlook import project, validate, convergence, REG, PLAY
from engine.scenarios import surname
from examples.demo import player


def test_branches_keep_real_history():
    p = player()
    rows = p.pop("game_history")
    p.update(
        id="1",
        injury="",
        fixtures=[
            dict(
                team="CLE",
                opponent="MIL",
                year=2027,
                date=f"2026-12-{i}",
                game_id=f"g{i}",
                state="STATUS_SCHEDULED",
                location="HOME",
                season_type=REG,
            )
            for i in (29, 30, 31)
        ],
    )
    branches = list(project(p, rows))
    assert len(branches) == 13
    assert branches[0]["alerts"]
    assert [
        (r["career"]["next_game"], r["career"]["next_dd"]) for r in branches[1:4]
    ] == [(666, 118), (667, 118), (667, 119)]
    assert len(rows) == 665 and len({tuple(r["recent"]) for r in branches}) == 1
    assert branches[-1]["career"]["next_dd"] == 120
    assert branches[-1]["season_stats"]["last_dd"] == "2026-12-30"
    hit = next(h for h in branches[0]["hits"] if h["dd"] == 118)
    assert {"DD", "edad"} <= hit["families"].keys()


def test_group_overlap():
    match = dict(
        value=46,
        relation="igual",
        evidence={
            "gematria": ["DOUBLE DOUBLE (Reduction)"],
            "fecha": ["jornada A", "jornada B"],
            "next_game": ["HOME", "equipo"],
        },
    )
    result = dict(
        player="A B",
        scenarios=[dict(next_dd=46, scopes=["a", "b"], matches=[match, match])],
    )
    hit = convergence(result)[0]
    assert len(hit["families"]) == 3 and hit["points"] == 6


def test_check_separates_postseason():
    rows = [dict(season="2025-26", season_type=REG)]
    assert validate(rows, {"2026-Regular Season": 1}) == {}
    assert validate(rows, {"2026-Playoffs": 1})["2026-Playoffs"] == [0, 1]
    assert surname("Jabari Smith Jr.") == "Smith"
    assert (
        history(
            {"seasonTypes": [{"displayName": "2025-26 Play In Regular Season"}]},
            date(2026, 12, 29),
            2026,
        )
        == []
    )


def test_archive_filters_events(monkeypatch, tmp_path):
    from engine import outlook

    raw = tmp_path / "archive.csv"
    raw.write_text(
        "game_id,season,season_type,game_date,athlete_id,team_abbreviation,"
        "opponent_team_abbreviation,home_away,did_not_play,points,rebounds,assists,steals,blocks\n"
        "1,2027,2,2026-12-11,1,BOS,SA,home,false,20,11,0,0,0\n"
        "2,2027,2,2026-12-15,1,BOS,SA,home,true,0,0,0,0,0\n"
        "3,2027,2,2026-12-16,1,BOS,SA,away,false,20,11,0,0,0\n"
        "4,2027,2,2026-12-17,1,BOS,SA,away,false,20,11,0,0,0\n"
    )
    monkeypatch.setattr(outlook, "boxes", lambda year, refresh: raw)
    rows, last = outlook.archive({"1"}, date(2026, 12, 17), 2004)
    assert last == "2026-12-16" and len(rows["1"]) == 1
    assert rows["1"][0]["dd"] == 1 and rows["1"][0]["opponent"] == "SAS"
