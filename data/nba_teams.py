
NBA_TEAMS = [
    {"name": "Atlanta Hawks", "city": "Atlanta", "nickname": "Hawks", "abbreviation": "ATL", "aliases": ["Atlanta", "Hawks"]},
    {"name": "Boston Celtics", "city": "Boston", "nickname": "Celtics", "abbreviation": "BOS", "aliases": ["Boston", "Celtics"]},
    {"name": "Brooklyn Nets", "city": "Brooklyn", "nickname": "Nets", "abbreviation": "BKN", "aliases": ["Brooklyn", "Nets"]},
    {"name": "Charlotte Hornets", "city": "Charlotte", "nickname": "Hornets", "abbreviation": "CHA", "aliases": ["Charlotte", "Hornets"]},
    {"name": "Chicago Bulls", "city": "Chicago", "nickname": "Bulls", "abbreviation": "CHI", "aliases": ["Chicago", "Bulls"]},
    {"name": "Cleveland Cavaliers", "city": "Cleveland", "nickname": "Cavaliers", "abbreviation": "CLE", "aliases": ["Cleveland", "Cavs"]},
    {"name": "Dallas Mavericks", "city": "Dallas", "nickname": "Mavericks", "abbreviation": "DAL", "aliases": ["Dallas", "Mavs"]},
    {"name": "Denver Nuggets", "city": "Denver", "nickname": "Nuggets", "abbreviation": "DEN", "aliases": ["Denver", "Nuggets"]},
    {"name": "Detroit Pistons", "city": "Detroit", "nickname": "Pistons", "abbreviation": "DET", "aliases": ["Detroit", "Pistons"]},
    {"name": "Golden State Warriors", "city": "Golden State", "nickname": "Warriors", "abbreviation": "GSW", "aliases": ["Golden State", "Warriors"]},
    {"name": "Houston Rockets", "city": "Houston", "nickname": "Rockets", "abbreviation": "HOU", "aliases": ["Houston", "Rockets"]},
    {"name": "Indiana Pacers", "city": "Indiana", "nickname": "Pacers", "abbreviation": "IND", "aliases": ["Indiana", "Pacers"]},
    {"name": "Los Angeles Clippers", "city": "Los Angeles", "nickname": "Clippers", "abbreviation": "LAC", "aliases": ["LA Clippers", "Clippers"]},
    {"name": "Los Angeles Lakers", "city": "Los Angeles", "nickname": "Lakers", "abbreviation": "LAL", "aliases": ["LA Lakers", "Lakers"]},
    {"name": "Memphis Grizzlies", "city": "Memphis", "nickname": "Grizzlies", "abbreviation": "MEM", "aliases": ["Memphis", "Grizzlies"]},
    {"name": "Miami Heat", "city": "Miami", "nickname": "Heat", "abbreviation": "MIA", "aliases": ["Miami", "Heat"]},
    {"name": "Milwaukee Bucks", "city": "Milwaukee", "nickname": "Bucks", "abbreviation": "MIL", "aliases": ["Milwaukee", "Bucks"]},
    {"name": "Minnesota Timberwolves", "city": "Minnesota", "nickname": "Timberwolves", "abbreviation": "MIN", "aliases": ["Minnesota", "Wolves"]},
    {"name": "New Orleans Pelicans", "city": "New Orleans", "nickname": "Pelicans", "abbreviation": "NOP", "aliases": ["New Orleans", "Pelicans", "Pels"]},
    {"name": "New York Knicks", "city": "New York", "nickname": "Knicks", "abbreviation": "NYK", "aliases": ["New York", "Knicks"]},
    {"name": "Oklahoma City Thunder", "city": "Oklahoma City", "nickname": "Thunder", "abbreviation": "OKC", "aliases": ["Oklahoma City", "Thunder"]},
    {"name": "Orlando Magic", "city": "Orlando", "nickname": "Magic", "abbreviation": "ORL", "aliases": ["Orlando", "Magic"]},
    {"name": "Philadelphia 76ers", "city": "Philadelphia", "nickname": "76ers", "abbreviation": "PHI", "aliases": ["Philadelphia", "Sixers", "76ers"]},
    {"name": "Phoenix Suns", "city": "Phoenix", "nickname": "Suns", "abbreviation": "PHX", "aliases": ["Phoenix", "Suns"]},
    {"name": "Portland Trail Blazers", "city": "Portland", "nickname": "Trail Blazers", "abbreviation": "POR", "aliases": ["Portland", "Blazers"]},
    {"name": "Sacramento Kings", "city": "Sacramento", "nickname": "Kings", "abbreviation": "SAC", "aliases": ["Sacramento", "Kings"]},
    {"name": "San Antonio Spurs", "city": "San Antonio", "nickname": "Spurs", "abbreviation": "SAS", "aliases": ["San Antonio", "Spurs"]},
    {"name": "Toronto Raptors", "city": "Toronto", "nickname": "Raptors", "abbreviation": "TOR", "aliases": ["Toronto", "Raptors"]},
    {"name": "Utah Jazz", "city": "Utah", "nickname": "Jazz", "abbreviation": "UTA", "aliases": ["Utah", "Jazz"]},
    {"name": "Washington Wizards", "city": "Washington", "nickname": "Wizards", "abbreviation": "WAS", "aliases": ["Washington", "Wizards"]},
]


def validate_team_catalog():
    if len(NBA_TEAMS) != 30:
        raise ValueError("El catálogo debe contener exactamente 30 equipos.")

    abbreviations = [team["abbreviation"] for team in NBA_TEAMS]

    if len(set(abbreviations)) != 30:
        raise ValueError("Hay abreviaturas duplicadas.")

    return True

# Current alignment. Earlier seasons must supply their own historical division.
DIVISIONS = {code: name for name, codes in {
    'Atlantic':'BOS BKN NYK PHI TOR', 'Central':'CHI CLE DET IND MIL',
    'Southeast':'ATL CHA MIA ORL WAS', 'Northwest':'DEN MIN OKC POR UTA',
    'Pacific':'GSW LAC LAL PHX SAC', 'Southwest':'DAL HOU MEM NOP SAS',
}.items() for code in codes.split()}
