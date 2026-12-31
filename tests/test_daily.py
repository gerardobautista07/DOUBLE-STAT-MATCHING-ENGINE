from datetime import date
from engine.daily import history, strongest, rank


def test_history():
    games = {i: dict(gameDate=f"2026-12-{i}T01:00:00+00:00",
                     team=dict(id="1", abbreviation="GS"), homeTeamId="1",
                     opponent=dict(abbreviation="NY")) for i in (28,29,30)}
    lines = [dict(eventId=i, stats=[10, 10 if i==28 else 9, 0, 0, 0]) for i in games]
    log = dict(names=["points","assists","blocks","steals","totalRebounds"], events=games,
               seasonTypes=[dict(displayName="2026-27 Regular Season", categories=[dict(events=lines)])])
    games_before = history(log, date(2026,12,29), 2027)
    assert [r["dd"] for r in games_before] == [1,0]
    assert games_before[0]["team"] == "GSW"
    assert games_before[0]["opponent"] == "NYK"


def test_no_repeated_points():
    match = dict(value=46, relation="igual", evidence=dict(
        gematria=["DOUBLE DOUBLE (Reduction)"], fecha=["a","b"], next_game=["c"]))
    scenario = dict(next_dd=46, scopes=["a","b"], matches=[match,match])
    assert strongest(dict(scenarios=[scenario,scenario]))["points"] == 7


def test_empty_slate():
    assert rank(dict(date="2026-12-30", captured="", games=[], players=[], errors=[]))["ranking"] == []
