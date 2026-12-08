"""nflverse weekly stats, rosters, schedule and replacement level.

Every parser takes an optional local file path so tests never touch the
network; with no path the file is downloaded (and cached) first.
"""
import csv
import shutil
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

RELEASES = 'https://github.com/nflverse/nflverse-data/releases/download'
# Verified December 2026: stats_player_week_{year}.csv covers 2010 onward
# (team column `team`). The older player_stats_{year}.csv (team column
# `recent_team`) stops at 2024, so it is only a fallback.
STATS_URL = RELEASES + '/stats_player/stats_player_week_{year}.csv'
STATS_FALLBACK_URL = RELEASES + '/player_stats/player_stats_{year}.csv'
ROSTER_URL = RELEASES + '/weekly_rosters/roster_weekly_{year}.csv'
SCHEDULE_URL = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'

CACHE_DIR = '.cache/nflverse'
POSITIONS = ('QB', 'RB', 'WR', 'TE')
WEEKS = 17
# Rank of the replacement-level player at each position (QB13, RB25, WR31, TE13).
REPLACEMENT_RANK = {'QB': 13, 'RB': 25, 'WR': 31, 'TE': 13}
# Weekly rosters before 2016 use different codes than the schedule.
ROSTER_TEAM_TO_SCHEDULE = {'ARZ': 'ARI', 'BLT': 'BAL', 'CLV': 'CLE', 'HST': 'HOU', 'SL': 'STL'}


def download(url, cache_dir=CACHE_DIR, refresh=False):
    """Download url into cache_dir and return the path.

    An existing cached file is reused unless refresh=True.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / url.rsplit('/', 1)[-1]
    if dest.exists() and not refresh:
        return dest
    request = urllib.request.Request(url, headers={'User-Agent': 'nflverse-fetch'})
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as tmp:
        try:
            with urllib.request.urlopen(request, timeout=120) as resp:
                shutil.copyfileobj(resp, tmp)
        except BaseException:
            tmp.close()
            Path(tmp.name).unlink()
            raise
    Path(tmp.name).replace(dest)
    return dest


def _read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _stats_path(year, path, refresh):
    if path is not None:
        return path
    try:
        return download(STATS_URL.format(year=year), refresh=refresh)
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
        return download(STATS_FALLBACK_URL.format(year=year), refresh=refresh)


def weekly_ppr(year, path=None, refresh=False):
    """{player_id: {'name', 'pos', 'wk': [17 floats], 'total'}} for QB/RB/WR/TE.

    Regular-season weeks 1-17 only; weeks with no row are 0.
    """
    players = {}
    for row in _read(_stats_path(year, path, refresh)):
        pos = row['position']
        if row['season_type'] != 'REG' or pos not in POSITIONS:
            continue
        week = int(row['week'])
        if not 1 <= week <= WEEKS:
            continue
        pid = row['player_id']
        rec = players.setdefault(pid, {
            'name': row.get('player_display_name') or row.get('player_name'),
            'pos': pos,
            'wk': [0.0] * WEEKS,
        })
        rec['wk'][week - 1] += float(row['fantasy_points_ppr'] or 0)
    for rec in players.values():
        rec['wk'] = [round(v, 1) for v in rec['wk']]
        rec['total'] = round(sum(rec['wk']), 1)
    return players


def first_game_team(year, path=None, refresh=False):
    """{player_id: team} from each QB/RB/WR/TE's earliest regular-season stats row.

    Fallback for players absent from the preseason roster (late signings).
    Team codes are nflverse stats codes, not necessarily the schedule's.
    """
    first = {}
    for row in _read(_stats_path(year, path, refresh)):
        if row['season_type'] != 'REG' or row['position'] not in POSITIONS:
            continue
        week = int(row['week'])
        if not 1 <= week <= WEEKS:
            continue
        team = row.get('team') or row.get('recent_team')
        pid = row['player_id']
        if team and (pid not in first or week < first[pid][0]):
            first[pid] = (week, team)
    return {pid: team for pid, (_, team) in first.items()}


def _games(year, path, refresh):
    if path is None:
        path = download(SCHEDULE_URL, refresh=refresh)
    return [g for g in _read(path) if g['season'] == str(year) and g['game_type'] == 'REG']


def last_completed_week(year, schedule_path=None, refresh=False):
    """Highest week <= 17 in which every scheduled game has a score.

    17 for a finished season; lower while the season is in progress.
    """
    scored = {}
    for g in _games(year, schedule_path, refresh):
        week = int(g['week'])
        if week > WEEKS:
            continue
        done = g['home_score'] != '' and g['away_score'] != ''
        scored[week] = scored.get(week, True) and done
    return max((w for w, done in scored.items() if done), default=0)


def last_stats_week(year, path=None, refresh=False):
    """Highest regular-season week (<= 17) that has any row in the stats file.

    The stats release can lag the schedule's final scores; capping at this
    keeps an unstatted week from shipping as zeros.
    """
    weeks = [int(r['week']) for r in _read(_stats_path(year, path, refresh))
             if r['season_type'] == 'REG' and 1 <= int(r['week']) <= WEEKS]
    return max(weeks, default=0)


def preseason_team(year, path=None, refresh=False):
    """{player_id: team} from the Week 1 regular-season weekly roster.

    A team with no Week 1 roster (2017 MIA/TB, postponed by a hurricane)
    uses its earliest available week. Team codes follow the schedule file.
    """
    if path is None:
        path = download(ROSTER_URL.format(year=year), refresh=refresh)
    rows = [r for r in _read(path) if r['game_type'] == 'REG' and r['gsis_id']]
    first_week = {}
    for r in rows:
        team, week = r['team'], int(r['week'])
        first_week[team] = min(first_week.get(team, week), week)
    teams = {}
    for r in rows:
        if int(r['week']) != first_week[r['team']]:
            continue
        pid = r['gsis_id']
        # A player listed by two teams in Week 1 keeps the one not cut.
        if pid not in teams or (teams[pid][1] == 'CUT' and r['status'] != 'CUT'):
            teams[pid] = (ROSTER_TEAM_TO_SCHEDULE.get(r['team'], r['team']), r['status'])
    return {pid: team for pid, (team, _) in teams.items()}


def bye_weeks(year, path=None, refresh=False):
    """{team: first week in 1..17 with no game, or None}."""
    playing = {}
    for g in _games(year, path, refresh):
        week = int(g['week'])
        for team in (g['home_team'], g['away_team']):
            playing.setdefault(team, set()).add(week)
    return {
        team: next((w for w in range(1, WEEKS + 1) if w not in weeks), None)
        for team, weeks in playing.items()
    }


def replacement(weekly, weeks):
    """Weekly replacement level per position: the season total of the
    QB13/RB25/WR31/TE13 (ranked by total among all players there) / weeks."""
    out = {}
    for pos, rank in REPLACEMENT_RANK.items():
        totals = sorted((p['total'] for p in weekly.values() if p['pos'] == pos), reverse=True)
        out[pos] = totals[rank - 1] / weeks if len(totals) >= rank else 0.0
    return out
