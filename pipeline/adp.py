"""Preseason ADP from Fantasy Football Calculator, matched to nflverse ids.

python3 -m pipeline.adp --year 2014

ADP comes from real mock-draft averages (never expert rankings). Each season's
page, date range and whether it extends past Week 1 are recorded in
data/adp/sources.json.
"""
import argparse
import csv
import json
import re
import time
import urllib.request
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

from pipeline import nflverse, season

ROOT = Path(__file__).resolve().parents[1]
ADP_DIR = ROOT / 'data' / 'adp'
URL = 'https://fantasyfootballcalculator.com/adp/ppr/12-team/all/{year}'
SITE = 'Fantasy Football Calculator'
MIN_ROWS = 100
SUFFIXES = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
FIELDS = ('name', 'pos', 'team', 'adp')


# --- schedule ---------------------------------------------------------------

def week1_date(year, schedule_path=None):
    """Earliest Week 1 regular-season game day of the year."""
    if schedule_path is None:
        schedule_path = nflverse.download(nflverse.SCHEDULE_URL)
    days = [g['gameday'] for g in nflverse._read(schedule_path)
            if g['season'] == str(year) and g['game_type'] == 'REG' and g['week'] == '1']
    if not days:
        raise ValueError(f'no Week 1 games found for {year}')
    return date.fromisoformat(min(days))


# --- parsing ----------------------------------------------------------------

class _TableParser(HTMLParser):
    """Collects the first ADP table as a list of rows of cell texts."""

    def __init__(self):
        super().__init__()
        self.rows, self._row, self._cell, self._in_adp = [], None, None, False

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self._in_adp = 'adp' in (dict(attrs).get('class') or '').split()
        elif self._in_adp and tag == 'tr':
            self._row = []
        elif self._in_adp and tag in ('td', 'th') and self._row is not None:
            self._cell = []
        elif tag == 'br' and self._cell is not None:
            self._cell.append(' ')

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self._cell is not None:
            self._row.append(' '.join(''.join(self._cell).split()))
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag == 'table':
            self._in_adp = False


def _meta(html):
    m = re.search(r'Data from\s+(\d+)\s+(?:<[^>]*>)?\s*fantasy football mock drafts(?:</a>)?\s+between\s+'
                  r'([A-Za-z]+ \d+, \d{4})\s+and\s+([A-Za-z]+ \d+, \d{4})', html)
    if not m:
        raise ValueError('mock-draft date range not found on page')
    day = lambda s: datetime.strptime(s, '%B %d, %Y').date().isoformat()
    return {'drafts': int(m.group(1)), 'start': day(m.group(2)), 'end': day(m.group(3))}


def parse_ffc(html, min_rows=MIN_ROWS):
    """(rows, meta) from an FFC ADP page; QB/RB/WR/TE only.

    Columns are located from the header row (some years have a Bye column).
    """
    parser = _TableParser()
    parser.feed(html)
    header = next((r for r in parser.rows if 'Name' in r and 'Overall' in r), None)
    if header is None:
        raise ValueError('ADP table header not found (page layout changed?)')
    idx = {h: header.index(h) for h in ('Name', 'Pos', 'Team', 'Overall')}
    rows = []
    for r in parser.rows:
        if r is header or len(r) <= idx['Overall'] or r[idx['Pos']] not in nflverse.POSITIONS:
            continue
        rows.append({'name': r[idx['Name']], 'pos': r[idx['Pos']], 'team': r[idx['Team']],
                     'adp': float(r[idx['Overall']])})
    if len(rows) < min_rows:
        raise ValueError(f'only {len(rows)} ADP rows parsed (need {min_rows})')
    return rows, _meta(html)


def fetch(url, tries=3):
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (adp-fetch)'})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=60) as resp:
                return resp.read().decode('utf-8')
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


# --- collection -------------------------------------------------------------

def _update_sources(year, source):
    path = ADP_DIR / 'sources.json'
    sources = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    sources[str(year)] = source
    ADP_DIR.mkdir(parents=True, exist_ok=True)
    ordered = dict(sorted(sources.items()))
    path.write_text(json.dumps(ordered, indent=2) + '\n', encoding='utf-8')


def collect(year):
    """Fetch, parse and store one season's ADP. Returns (rows, source), or
    (None, None) with a null source recorded when it cannot be collected."""
    url = URL.format(year=year)
    try:
        rows, meta = parse_ffc(fetch(url), min_rows=MIN_ROWS)
        week1 = week1_date(year)
    except (OSError, ValueError) as err:
        print(f'{year}: no ADP collected ({err})')
        _update_sources(year, None)
        return None, None
    ADP_DIR.mkdir(parents=True, exist_ok=True)
    with open(ADP_DIR / f'{year}.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    source = {'site': SITE, 'url': url, **meta, 'week1': week1.isoformat(),
              'after_kickoff': date.fromisoformat(meta['end']) > week1}
    _update_sources(year, source)
    return rows, source


# --- name matching ----------------------------------------------------------

def normalize(name):
    """Lowercase, drop . ' - and generational suffixes, collapse spaces."""
    text = re.sub(r"[.'’-]", '', name.lower())
    words = [w for w in text.split() if w not in SUFFIXES]
    return ' '.join(words)


def load_overrides(path=None):
    """{(adp_name, pos[, team]): player_id} from name_overrides.csv ({} if absent).

    The team column is optional; a row with a team only applies to ADP rows
    with that team and wins over a row without one."""
    path = Path(path) if path else ADP_DIR / 'name_overrides.csv'
    if not path.exists():
        return {}
    with open(path, newline='', encoding='utf-8') as f:
        return {((r['adp_name'], r['pos'], r['team']) if r.get('team')
                 else (r['adp_name'], r['pos'])): r['nflverse_player_id']
                for r in csv.DictReader(f)}


def load_roster(year, path=None):
    """{player_id: {'name','pos','weeks'}} for QB/RB/WR/TE on that season's
    regular-season weekly rosters; resolves players with no stats rows."""
    if path is None:
        path = nflverse.download(nflverse.ROSTER_URL.format(year=year))
    seen = {}
    for r in nflverse._read(path):
        if r['game_type'] != 'REG' or not r['gsis_id'] or r['position'] not in nflverse.POSITIONS:
            continue
        rec = seen.setdefault(r['gsis_id'], {'name': r['full_name'], 'pos': r['position'], 'weeks': set()})
        rec['weeks'].add(r['week'])
    return {pid: {**rec, 'weeks': len(rec['weeks'])} for pid, rec in seen.items()}


def match(rows, weekly, overrides, roster=None, teams=None):
    """(matched, unmatched): rows gain 'player_id'.

    Candidates come from `weekly` (stats) and `roster` (weekly rosters, for
    players with no stats). Matching is on (normalized name, pos); with several
    candidates, those on the row's team (`teams`: {player_id: preseason team})
    are preferred, then the one with most games played, then most roster weeks.
    """
    teams = teams or {}
    valid = set(teams.values())
    candidates = {}

    def add(pid, name, pos, games, weeks):
        candidates.setdefault((normalize(name), pos), {})[pid] = (games, weeks)

    roster = roster or {}
    for pid, p in weekly.items():
        add(pid, p['name'], p['pos'], sum(1 for v in p['wk'] if v), roster.get(pid, {}).get('weeks', 0))
    for pid, p in roster.items():
        if pid not in weekly:
            add(pid, p['name'], p['pos'], 0, p['weeks'])

    matched, unmatched = [], []
    for row in rows:
        team = season.normalize_team(row.get('team'), valid)
        pid = overrides.get((row['name'], row['pos'], row.get('team'))) \
            or overrides.get((row['name'], row['pos']))
        if pid is None:
            options = candidates.get((normalize(row['name']), row['pos']))
            if options:
                same_team = {k: v for k, v in options.items() if teams.get(k) == team}
                options = same_team or options
                pid = max(options, key=lambda k: (options[k], k))
        if pid is None:
            unmatched.append(row)
        else:
            matched.append({**row, 'player_id': pid})
    return matched, unmatched


def main(argv=None):
    ap = argparse.ArgumentParser(description='Collect and match one season of preseason ADP.')
    ap.add_argument('--year', type=int, required=True)
    args = ap.parse_args(argv)
    rows, source = collect(args.year)
    if rows is None:
        print(f'{args.year}: no source')
        return
    weekly = nflverse.weekly_ppr(args.year)
    matched, unmatched = match(rows, weekly, load_overrides(), roster=load_roster(args.year),
                               teams=nflverse.preseason_team(args.year))
    print(f"{args.year}: {source['site']} {source['url']}")
    print(f"  mock drafts {source['start']} to {source['end']} ({source['drafts']} drafts); "
          f"Week 1 {source['week1']}; after kickoff: {source['after_kickoff']}")
    print(f'  rows {len(rows)}, matched {len(matched)}, unmatched {len(unmatched)}')
    for r in unmatched:
        print(f"  unmatched: {r['name']} ({r['pos']} {r['team']}, ADP {r['adp']})")


if __name__ == '__main__':
    main()
