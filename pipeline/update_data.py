"""Build src/data/season-YYYY.js for each season from nflverse + stored ADP.

python3 -m pipeline.update_data [--seasons 2010-2026] [--current 2026]
                                [--collect-adp] [--no-build]
"""
import argparse
import csv
import json
import subprocess
import sys
import urllib.error
from pathlib import Path

from pipeline import nflverse, season, write_js

ROOT = Path(__file__).resolve().parents[1]
ADP_DIR = ROOT / 'data' / 'adp'
OUT_DIR = ROOT / 'src' / 'data'
FIRST_SEASON = 2010


class SeasonError(Exception):
    """A season that cannot be written correctly."""


def parse_seasons(text):
    """'2010-2026', '2014', or '2014,2016-2018' -> sorted list of years."""
    years = set()
    for part in text.split(','):
        lo, _, hi = part.strip().partition('-')
        years.update(range(int(lo), int(hi or lo) + 1))
    return sorted(years)


def _adp_module():
    try:
        from pipeline import adp
    except ImportError:
        sys.exit('pipeline.adp is not available (ADP collection and matching are not built '
                 'yet); cannot load or collect ADP.')
    return adp


def load_sources():
    path = ADP_DIR / 'sources.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def load_overrides():
    """{(adp_name, pos[, team]): player_id} from data/adp/name_overrides.csv."""
    return _adp_module().load_overrides()


def read_adp_csv(year):
    with open(ADP_DIR / f'{year}.csv', newline='', encoding='utf-8') as f:
        return [dict(r, adp=float(r['adp'])) for r in csv.DictReader(f)]


def load_prev_weekly(year):
    try:
        return nflverse.weekly_ppr(year - 1)
    except urllib.error.HTTPError as err:
        print(f'  note: no {year - 1} stats ({err}); decoys unavailable for {year}')
        return {}


def process_season(year, current, collect_adp):
    """Build and write one season. Returns a summary dict, or None if skipped."""
    refresh = year == current
    sources = load_sources()
    if str(year) in sources and sources[str(year)] is None and not collect_adp:
        print(f'{year}: skipped (no ADP source recorded)')
        return None
    if collect_adp or str(year) not in sources:
        if not collect_adp:
            print(f'{year}: skipped (no ADP stored; rerun with --collect-adp)')
            return None
        rows, source = _adp_module().collect(year)
        if rows is None:
            print(f'{year}: skipped (no ADP source found)')
            return None
        sources = load_sources()
    source = sources.get(str(year))
    if source is None:
        print(f'{year}: skipped (no ADP source recorded)')
        return None

    # The stats release can lag the schedule's scores: never ship a week with no stats.
    last_week = nflverse.last_completed_week(year, refresh=refresh)
    if last_week:
        last_week = min(last_week, nflverse.last_stats_week(year, refresh=refresh))
    if last_week == 0:
        print(f'{year}: skipped (no completed week yet)')
        return None
    weekly = nflverse.weekly_ppr(year, refresh=refresh)
    adp = _adp_module()
    teams = nflverse.preseason_team(year, refresh=refresh)
    matched, unmatched = adp.match(read_adp_csv(year), weekly, load_overrides(),
                                   roster=adp.load_roster(year), teams=teams)
    snapshot = source.get('snapshot') or source['end']
    record, info = season.build_season_detailed(
        year, weekly, load_prev_weekly(year), matched,
        teams,
        nflverse.bye_weeks(year, refresh=refresh), last_week,
        {'site': source['site'], 'snapshot': snapshot, 'url': source['url']},
        first_game=nflverse.first_game_team(year, refresh=refresh))
    if info['decoys'] < info['breakouts']:
        raise SeasonError(f"{info['decoys']} decoys for {info['breakouts']} breakouts; "
                          'refusing to write a pool that exposes the breakouts')
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f'season-{year}.js').write_text(write_js.to_js(record), encoding='utf-8')
    return {'year': year, 'site': source['site'], 'snapshot': snapshot,
            'players': len(record['players']), 'breakouts': info['breakouts'], 'decoys': info['decoys'],
            'unmatched': len(unmatched), 'unmatched_names': [r['name'] for r in unmatched],
            'lastWeek': last_week}


def print_summary(rows):
    print()
    print(f"{'season':<7}{'source':<26}{'snapshot':<12}{'players':>8}{'breakouts':>10}{'decoys':>8}{'unmatched':>10}")
    for r in rows:
        print(f"{r['year']:<7}{r['site']:<26}{r['snapshot']:<12}{r['players']:>8}"
              f"{r['breakouts']:>10}{r['decoys']:>8}{r['unmatched']:>10}")
    for r in rows:
        if r['unmatched_names']:
            print(f"unmatched {r['year']}: {', '.join(r['unmatched_names'])}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--seasons', default=f'{FIRST_SEASON}-2026')
    ap.add_argument('--current', type=int, default=2026,
                    help='season in progress; its stats are always re-downloaded')
    ap.add_argument('--collect-adp', action='store_true',
                    help='collect ADP from Fantasy Football Calculator instead of using stored CSVs')
    ap.add_argument('--no-build', action='store_true', help='skip tools/build.sh')
    args = ap.parse_args(argv)

    summary, failed = [], []
    for year in parse_seasons(args.seasons):
        try:
            result = process_season(year, args.current, args.collect_adp)
        except SeasonError as err:
            print(f'{year}: ERROR, not written: {err}', file=sys.stderr)
            failed.append(year)
            continue
        if result:
            print(f"{year}: wrote src/data/season-{year}.js (through week {result['lastWeek']})")
            summary.append(result)
    print_summary(summary)
    if not args.no_build:
        subprocess.run([str(ROOT / 'tools' / 'build.sh')], check=True)
    if failed:
        sys.exit(f'seasons not written: {", ".join(map(str, failed))}')


if __name__ == '__main__':
    main()
