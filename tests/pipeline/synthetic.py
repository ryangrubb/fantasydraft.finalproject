"""Deterministic synthetic season inputs, shared by the season tests and the
fixture generator (python3 -m tests.pipeline.synthetic)."""
import random
from pathlib import Path

from pipeline import season, write_js

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures' / 'season-fixture.js'
TEAMS = ['ARI', 'ATL', 'BAL', 'BUF', 'CAR', 'CHI', 'CIN', 'CLE', 'DAL', 'DEN', 'DET', 'GB',
         'HOU', 'IND', 'JAX', 'KC', 'LAC', 'LAR', 'LV', 'MIA', 'MIN', 'NE', 'NO', 'NYG',
         'NYJ', 'PHI', 'PIT', 'SEA', 'SF', 'TB', 'TEN', 'WAS']
COUNTS = {'QB': 40, 'RB': 70, 'WR': 90, 'TE': 40}


def make_weekly(seed, prefix='P', noise=0.5, last_week=17):
    """{pid: {name,pos,wk,total}}; ids and baseline scoring are the same for
    every seed, only the noise differs."""
    rng = random.Random(seed)
    weekly = {}
    for pos, n in COUNTS.items():
        for i in range(n):
            base = {'QB': 20, 'RB': 14, 'WR': 13, 'TE': 9}[pos] * (1 - i / (n * 1.3))
            wk = [round(max(0.0, base + rng.gauss(0, noise)), 1) if w < last_week else 0.0
                  for w in range(17)]
            pid = f'{prefix}-{pos}{i:03d}'
            weekly[pid] = {'name': f'{prefix} {pos} {i:03d}', 'pos': pos, 'wk': wk,
                           'total': round(sum(wk), 1)}
    return weekly


def adp_rows(weekly, count=150, skip=(), prefix='P'):
    """ADP rows ranked by the noiseless baseline value over replacement
    (i.e. independent of the given weekly's noise), excluding ids in skip."""
    clean = make_weekly(0, prefix=prefix, noise=0.0)
    repl = {pos: sorted((p['total'] for p in clean.values() if p['pos'] == pos),
                        reverse=True)[rank - 1]
            for pos, rank in {'QB': 13, 'RB': 25, 'WR': 31, 'TE': 13}.items()}
    ids = sorted((pid for pid in clean if pid not in skip),
                 key=lambda pid: (-(clean[pid]['total'] - repl[clean[pid]['pos']]), pid))
    rows = []
    for rank, pid in enumerate(ids[:count], 1):
        p = weekly[pid]
        rows.append({'name': p['name'], 'pos': p['pos'], 'team': TEAMS[rank % 32],
                     'adp': float(rank), 'player_id': pid})
    return rows


def make_byes():
    return {t: 5 + i % 10 for i, t in enumerate(TEAMS)}


def fixture_record():
    weekly = make_weekly(1, prefix='FX')
    prev = make_weekly(2, prefix='FX')
    # Six players outside the ADP list score big: they become breakouts.
    outside = ['FX-WR089', 'FX-WR088', 'FX-RB069', 'FX-RB068', 'FX-TE039', 'FX-QB039']
    for pid in outside:
        weekly[pid]['wk'] = [30.0] * 17
        weekly[pid]['total'] = 510.0
    rows = adp_rows(weekly, skip=outside, prefix='FX')
    teams = {pid: TEAMS[i % 32] for i, pid in enumerate(sorted(weekly))}
    source = {'site': 'Fixture', 'snapshot': '2099-09-01', 'url': 'https://example.invalid/fixture'}
    return season.build_season(2099, weekly, prev, rows, teams, make_byes(), 17, source)


if __name__ == '__main__':
    FIXTURE.write_text(write_js.to_js(fixture_record()), encoding='utf-8')
    print('wrote', FIXTURE)
