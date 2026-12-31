from datetime import date

from engine.scenarios import analyze, calendar_values, interval, number_links, slate
from examples.demo import player

DAY = date(2026, 12, 29)


def test_date_math():
    assert list(calendar_values(DAY).values()) == [363, 2, 1229, 2912, 87, 51, 24, 67, 22, 6]
    links = number_links(1300)
    assert ("índice primo", 118) in links[647]
    assert ("primo", 1229) in links[201]
    assert ("triangular", 666) in links[36]
    assert interval(date(2026, 8, 23), DAY)["meses|días"] == 46


def test_projection_and_cutoff():
    p = player()
    p["game_history"].append(dict(p["game_history"][0], game_date=DAY.isoformat()))
    r = analyze(p, DAY)
    assert r["alerts"] and r["stats"]["total / carrera"]["next_game"] == 666
    assert "next_dd" not in r["stats"]["total / AWAY"]
    assert any("117 a 118" in h and "cumpleaños" in h for h in r["highlights"])
    assert r["gematria"]["DOUBLE DOUBLE"]["Latin"] == 562
    assert r["recent_rate"] == .2


def test_playoffs():
    p = player()
    p["season_type"] = "Playoffs"
    r = analyze(p, DAY)
    assert r["stats"]["Playoffs / carrera"]["next_dd"] == 1
    assert "next_game" not in r["stats"]["Regular Season / carrera"]
    assert r["stats"]["total / carrera"]["next_dd"] == 118


def test_invalid_history():
    import pytest
    p = player()
    p["game_history"].append(p["game_history"][0])
    with pytest.raises(ValueError):
        analyze(p, DAY)


def test_source(monkeypatch):
    import data.nba_source as source
    def mock(pid, cutoff, rival, phase):
        assert (pid, cutoff, rival, phase) == (1, "2026-12-28", "MIL", "Both")
        return dict(player(), season_type="Both")
    monkeypatch.setattr(source, "fetch_player_complete_data", mock)
    p = dict(player_id=1, team="CLE", opponent="MIL", location="HOME")
    assert slate(dict(date=DAY.isoformat(), players=[p]))["players"][0]["alerts"]
