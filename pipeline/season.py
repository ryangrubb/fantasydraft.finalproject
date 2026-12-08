"""Build one season's player pool from nflverse data and matched preseason ADP.

No-hindsight rules: the ADP base is trimmed by ADP only, decoys are chosen
from the previous season, and a player's team is the preseason team.
"""
from pipeline import nflverse

BASE_SIZE = 150
WEEKS = nflverse.WEEKS

# Codes that name the same franchise across nflverse files, ADP sites and
# historic schedules. A team is mapped to whichever code the schedule uses.
_TEAM_GROUPS = [
    ('JAX', 'JAC'), ('LAR', 'LA', 'STL', 'SL'), ('LAC', 'SD'), ('LV', 'OAK', 'LVR'),
    ('WAS', 'WSH'), ('ARI', 'ARZ'), ('BAL', 'BLT'), ('CLE', 'CLV'), ('HOU', 'HST'),
    ('NO', 'NOR'), ('GB', 'GNB'), ('KC', 'KAN'), ('NE', 'NWE'), ('SF', 'SFO'), ('TB', 'TAM'),
]


def normalize_team(team, valid):
    """Return team spelled with a code in `valid` (the schedule's codes),
    or unchanged if it has no known alias there."""
    if not team or team in valid:
        return team or None
    for group in _TEAM_GROUPS:
        if team in group:
            return next((c for c in group if c in valid), team)
    return team


def _truncate(weekly, last_week):
    """Copy of weekly with weeks after last_week zeroed and totals rebuilt."""
    out = {}
    for pid, p in weekly.items():
        wk = [v if i < last_week else 0.0 for i, v in enumerate(p['wk'])]
        out[pid] = {'name': p['name'], 'pos': p['pos'], 'wk': wk, 'total': round(sum(wk), 1)}
    return out


def build_season_detailed(year, weekly, prev_weekly, adp_matched, teams, byes, last_week,
                          source, first_game=None):
    """Return (record, info) where info = {'breakouts': n, 'decoys': n}."""
    weekly = _truncate(weekly, last_week)
    repl = nflverse.replacement(weekly, last_week)
    first_game = first_game or {}

    # 1. ADP base: the top BASE_SIZE matched players by ADP alone.
    best = {}
    for row in adp_matched:
        pid = row['player_id']
        if (pid not in best or row['adp'] < best[pid]['adp']):
            best[pid] = row
    # Matched players with no stats this season stay (zeros): trimming uses ADP only.
    base = sorted(best.values(), key=lambda r: (r['adp'], r['player_id']))[:BASE_SIZE]
    pool = {r['player_id']: r for r in base}

    # 2. Breakouts: top BASE_SIZE by value over replacement among everyone.
    def value(pid):
        p = weekly[pid]
        return p['total'] - repl[p['pos']] * last_week
    ranked = sorted(weekly, key=lambda pid: (-value(pid), pid))[:BASE_SIZE]
    breakouts = [pid for pid in ranked if pid not in pool]

    # 3. Decoys: one per breakout, best previous-season totals; chosen from
    # last season only (existence of a row this season is the one filter).
    taken = set(pool) | set(breakouts)
    candidates = sorted((pid for pid in prev_weekly
                         if pid not in taken and pid in weekly),
                        key=lambda pid: (-prev_weekly[pid]['total'], pid))
    decoys = candidates[:len(breakouts)]

    valid = set(byes)

    def player(pid, adp_row):
        p = weekly.get(pid) or {'name': adp_row['name'], 'pos': adp_row['pos'],
                                'wk': [0.0] * WEEKS}
        # Preseason team = Week 1 roster. The ADP site's team column can
        # reflect later trades, so it is only a fallback.
        team = teams.get(pid) or (adp_row['team'] if adp_row is not None else None) \
            or first_game.get(pid)
        team = normalize_team(team, valid)
        return {
            'id': pid, 'name': p['name'], 'pos': p['pos'], 'team': team,
            'adp': adp_row['adp'] if adp_row is not None else None,
            'bye': byes.get(team) if team else None,
            'wk': p['wk'],
        }

    players = [player(pid, pool.get(pid)) for pid in sorted(set(pool) | set(breakouts) | set(decoys))]
    record = {
        'year': year,
        'weeks': WEEKS,
        'lastWeek': last_week,
        'repl': {pos: round(v, 3) for pos, v in repl.items()},
        'source': source,
        'players': players,
    }
    return record, {'breakouts': len(breakouts), 'decoys': len(decoys)}


def build_season(year, weekly, prev_weekly, adp_matched, teams, byes, last_week, source,
                 first_game=None):
    return build_season_detailed(year, weekly, prev_weekly, adp_matched, teams, byes,
                                 last_week, source, first_game)[0]
