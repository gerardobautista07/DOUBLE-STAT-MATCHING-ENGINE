"""Jornada artificial para comprobar los cálculos sin consultar la red."""
import json
from datetime import date, timedelta


def player(count=665):
    day = date(2026, 12, 29)
    games = []
    for i in range(count):
        dt = day - timedelta(days=2*(count-i))
        year = dt.year - (dt.month < 10)
        games.append(dict(game_id=str(i), game_date=dt.isoformat(),
                          season=f"{year}-{(year+1)%100:02}", season_type="Regular Season",
                          dd=int((i+1)*117//count > i*117//count), team="CLE",
                          opponent="MIL" if i%3 else "BOS", location="HOME" if i%2 else "AWAY"))
    return dict(player_name="Alex Ejemplo", team="CLE", opponent="MIL", location="HOME",
                birth_date="1999-09-02", arena="Rocket Arena", game_history=games)


if __name__ == "__main__":
    print(json.dumps({"date": "2026-12-29", "players": [player()]}))
