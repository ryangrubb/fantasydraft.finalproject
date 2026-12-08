import copy
import json
import subprocess
import unittest

from pipeline import season, write_js
from tests.pipeline import synthetic as syn

SOURCE = {'site': 'Test', 'snapshot': '2014-09-03', 'url': 'https://example.invalid/x'}
RECORD_KEYS = ['year', 'weeks', 'lastWeek', 'repl', 'source', 'players']
PLAYER_KEYS = ['id', 'name', 'pos', 'team', 'adp', 'bye', 'wk']


def build(weekly=None, prev=None, rows=None, last_week=17, teams=None, first_game=None):
    weekly = weekly if weekly is not None else syn.make_weekly(1)
    prev = prev if prev is not None else syn.make_weekly(2)
    rows = rows if rows is not None else syn.adp_rows(weekly)
    teams = teams if teams is not None else {}
    return season.build_season(2014, weekly, prev, rows, teams, syn.make_byes(), last_week,
                               SOURCE, first_game=first_game or {})


def boosted(outside_ids):
    weekly = syn.make_weekly(1)
    for pid in outside_ids:
        weekly[pid]['wk'] = [30.0] * 17
        weekly[pid]['total'] = 510.0
    return weekly


class PoolTest(unittest.TestCase):
    def setUp(self):
        self.outside = ['P-WR089', 'P-RB069']
        self.weekly = boosted(self.outside)
        self.prev = syn.make_weekly(2)
        self.rows = syn.adp_rows(self.weekly, skip=self.outside)

    def rec(self, **kw):
        return build(self.weekly, self.prev, self.rows, **kw)

    def by_id(self, rec):
        return {p['id']: p for p in rec['players']}

    def test_record_and_player_keys(self):
        rec = self.rec()
        self.assertEqual(list(rec), RECORD_KEYS)
        self.assertEqual((rec['year'], rec['weeks'], rec['lastWeek']), (2014, 17, 17))
        self.assertEqual(list(rec['repl']), ['QB', 'RB', 'WR', 'TE'])
        for p in rec['players']:
            self.assertEqual(list(p), PLAYER_KEYS)
            self.assertEqual(len(p['wk']), 17)

    def test_pool_contains_adp_top_150(self):
        rec = self.rec()
        ids = self.by_id(rec)
        top = sorted(self.rows, key=lambda r: r['adp'])[:150]
        for r in top:
            self.assertEqual(ids[r['player_id']]['adp'], r['adp'])

    def test_adp_trimmed_to_150_by_adp_only(self):
        # A matched row with a terrible ADP is trimmed even if the player scores well.
        star = 'P-QB000'
        rows = syn.adp_rows(self.weekly, count=160, skip=self.outside)
        rows = [dict(r, adp=999.0) if r['player_id'] == star else r for r in rows]
        rec = build(self.weekly, self.prev, rows)
        got = {p['id']: p for p in rec['players']}
        self.assertEqual(sum(p['adp'] is not None for p in rec['players']), 150)
        self.assertTrue(all(p['adp'] is None or p['adp'] <= 151 for p in rec['players']))
        self.assertIsNone(got[star]['adp'])  # re-enters only as a null-ADP breakout

    def test_top_adp_player_with_no_stats_stays_with_zero_weeks(self):
        ghost = 'P-QB002'
        weekly = {k: v for k, v in self.weekly.items() if k != ghost}
        rows = syn.adp_rows(self.weekly, count=160, skip=self.outside)
        self.assertLess([r['player_id'] for r in rows].index(ghost), 10)
        rec = build(weekly, self.prev, rows)
        got = self.by_id(rec)
        self.assertEqual(got[ghost]['wk'], [0.0] * 17)
        self.assertEqual(got[ghost]['name'], self.weekly[ghost]['name'])
        self.assertEqual(got[ghost]['pos'], 'QB')
        base = {p['id'] for p in rec['players'] if p['adp'] is not None}
        self.assertEqual(base, {r['player_id'] for r in sorted(rows, key=lambda r: r['adp'])[:150]})

    def test_high_scorer_outside_adp_is_breakout_with_null_adp(self):
        ids = self.by_id(self.rec())
        for pid in self.outside:
            self.assertIn(pid, ids)
            self.assertIsNone(ids[pid]['adp'])

    def test_decoy_count_equals_breakout_count(self):
        rec = self.rec()
        nulls = {p['id'] for p in rec['players'] if p['adp'] is None}
        self.assertTrue(set(self.outside) <= nulls)
        self.assertEqual(len(nulls), 2 * len(self.outside))
        self.assertFalse(nulls & {r['player_id'] for r in self.rows})

    def test_decoys_come_from_prev_totals_and_have_a_row_this_season(self):
        rec = self.rec()
        decoys = [p for p in rec['players'] if p['adp'] is None and p['id'] not in self.outside]
        pool_ids = {p['id'] for p in rec['players']}
        self.assertEqual(len(pool_ids), len(rec['players']))
        excluded = {r['player_id'] for r in self.rows} | set(self.outside)
        eligible = sorted((pid for pid in self.prev if pid not in excluded and pid in self.weekly),
                          key=lambda pid: (-self.prev[pid]['total'], pid))
        self.assertEqual({d['id'] for d in decoys}, set(eligible[:len(decoys)]))

    def test_decoys_ignore_this_seasons_totals(self):
        base = {p['id'] for p in self.rec()['players']}
        a, b = sorted((pid for pid in self.weekly if pid not in base),
                      key=lambda pid: (self.weekly[pid]['total'], pid))[:2]
        swapped = copy.deepcopy(self.weekly)
        swapped[a]['wk'], swapped[b]['wk'] = swapped[b]['wk'], swapped[a]['wk']
        swapped[a]['total'], swapped[b]['total'] = swapped[b]['total'], swapped[a]['total']
        self.assertNotEqual(self.weekly[a]['total'], self.weekly[b]['total'])
        again = {p['id'] for p in build(swapped, self.prev, self.rows)['players']}
        self.assertEqual(base, again)

    def test_decoy_without_row_this_season_is_skipped(self):
        prev = copy.deepcopy(self.prev)
        top = max((p for p in prev if p not in {r['player_id'] for r in self.rows}),
                  key=lambda p: (prev[p]['total'], p))
        weekly = {k: v for k, v in self.weekly.items() if k != top}
        ids = self.by_id(build(weekly, prev, [r for r in self.rows if r['player_id'] != top]))
        self.assertNotIn(top, ids)

    def test_in_progress_season_zeroes_later_weeks(self):
        rec = self.rec(last_week=9)
        self.assertEqual(rec['lastWeek'], 9)
        self.assertEqual(rec['weeks'], 17)
        for p in rec['players']:
            self.assertEqual(p['wk'][9:], [0.0] * 8)
        self.assertTrue(any(v > 0 for p in rec['players'] for v in p['wk'][:9]))

    def test_repl_uses_last_week(self):
        w = {pid: dict(p, wk=list(p['wk'])) for pid, p in self.weekly.items()}
        rec = build(w, self.prev, self.rows, last_week=17)
        totals = sorted((p['total'] for p in w.values() if p['pos'] == 'QB'), reverse=True)
        self.assertAlmostEqual(rec['repl']['QB'], totals[12] / 17, places=2)


class TeamAndByeTest(unittest.TestCase):
    def setUp(self):
        self.weekly = syn.make_weekly(1)
        self.weekly['P-WR089']['wk'] = [30.0] * 17
        self.weekly['P-WR089']['total'] = 510.0
        self.weekly['P-WR088']['wk'] = [30.0] * 17
        self.weekly['P-WR088']['total'] = 510.0
        self.rows = syn.adp_rows(self.weekly, skip=['P-WR089', 'P-WR088'])

    def players(self, **kw):
        rec = build(self.weekly, None, self.rows, **kw)
        return {p['id']: p for p in rec['players']}

    def test_preseason_roster_team_wins_over_adp_row_and_bye_follows(self):
        # The ADP site's team column can reflect later trades (2022 McCaffrey).
        row = self.rows[0]
        p = self.players(teams={row['player_id']: 'KC'})[row['player_id']]
        self.assertEqual(p['team'], 'KC')
        self.assertEqual(p['bye'], syn.make_byes()['KC'])

    def test_adp_row_team_is_fallback_without_roster_team(self):
        row = self.rows[0]
        p = self.players(teams={})[row['player_id']]
        self.assertEqual(p['team'], row['team'])

    def test_null_adp_uses_preseason_team_then_first_game(self):
        got = self.players(teams={'P-WR089': 'KC'}, first_game={'P-WR089': 'DAL', 'P-WR088': 'DEN'})
        self.assertEqual(got['P-WR089']['team'], 'KC')
        self.assertEqual(got['P-WR088']['team'], 'DEN')
        self.assertEqual(got['P-WR088']['bye'], syn.make_byes()['DEN'])

    def test_unknown_team_gives_null_bye(self):
        got = self.players(teams={}, first_game={})
        self.assertIsNone(got['P-WR089']['team'])
        self.assertIsNone(got['P-WR089']['bye'])

    def test_adp_team_codes_normalised_to_schedule(self):
        valid = {'JAX', 'LAR', 'LAC', 'LV', 'WAS', 'ARI'}
        for given, want in [('JAC', 'JAX'), ('LA', 'LAR'), ('SD', 'LAC'), ('OAK', 'LV'),
                            ('WSH', 'WAS'), ('ARZ', 'ARI'), ('JAX', 'JAX')]:
            self.assertEqual(season.normalize_team(given, valid), want)
        # Historic schedule codes stay when the schedule uses them.
        old = {'JAX', 'LA', 'SD', 'OAK', 'STL'}
        self.assertEqual(season.normalize_team('LAR', old), 'LA')
        self.assertEqual(season.normalize_team('LAC', old), 'SD')
        self.assertEqual(season.normalize_team('LV', old), 'OAK')
        self.assertEqual(season.normalize_team('LAR', {'STL'}), 'STL')
        self.assertEqual(season.normalize_team('XXX', old), 'XXX')
        self.assertIsNone(season.normalize_team(None, old))


class ToJsTest(unittest.TestCase):
    def run_node(self, js, expr):
        out = subprocess.run(['node', '-e', js + ';console.log(JSON.stringify(' + expr + '))'],
                             capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_defines_season_with_exact_keys(self):
        rec = build()
        js = write_js.to_js(rec)
        got = self.run_node(js, 'globalThis.BK.seasons[2014]')
        self.assertEqual(list(got), RECORD_KEYS)
        self.assertEqual(got, rec)
        self.assertEqual(list(got['players'][0]), PLAYER_KEYS)

    def test_keeps_existing_seasons_and_escapes_unicode(self):
        rec = build()
        rec['players'][0]['name'] = 'José </script> O '
        js = 'globalThis.BK={seasons:{1:{year:1}}};' + write_js.to_js(rec)
        got = self.run_node(js, '[Object.keys(globalThis.BK.seasons), BK.seasons[2014].players[0].name]')
        self.assertEqual(got[0], ['1', '2014'])
        self.assertEqual(got[1], rec['players'][0]['name'])
        self.assertTrue(js.isascii())


class FixtureTest(unittest.TestCase):
    def test_committed_fixture_matches_generator(self):
        self.assertEqual(syn.FIXTURE.read_text(encoding='utf-8'),
                         write_js.to_js(syn.fixture_record()))

    def test_fixture_shape(self):
        rec = syn.fixture_record()
        self.assertEqual((rec['year'], rec['lastWeek'], rec['source']['site']), (2099, 17, 'Fixture'))
        self.assertTrue(155 <= len(rec['players']) <= 175)
        self.assertEqual({p['pos'] for p in rec['players']}, {'QB', 'RB', 'WR', 'TE'})


if __name__ == '__main__':
    unittest.main()
