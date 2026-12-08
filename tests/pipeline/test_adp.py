import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

from pipeline import adp

FIX = Path(__file__).resolve().parents[1] / 'fixtures'
ADP_FIX = FIX / 'adp'


def page(name):
    return (ADP_FIX / name).read_text(encoding='utf-8')


class ParseFfcTest(unittest.TestCase):
    def test_2010_layout_without_bye_column(self):
        rows, meta = adp.parse_ffc(page('ffc2010.html'), min_rows=30)
        self.assertEqual(rows[0], {'name': 'Chris Johnson', 'pos': 'RB', 'team': 'TEN', 'adp': 1.4})
        self.assertEqual([r['name'] for r in rows[:3]],
                         ['Chris Johnson', 'Adrian Peterson', rows[2]['name']])
        self.assertIsInstance(rows[1]['adp'], float)
        self.assertEqual(meta, {'drafts': 898, 'start': '2010-09-03', 'end': '2010-09-08'})

    def test_2026_layout_with_bye_column(self):
        rows, meta = adp.parse_ffc(page('ffc2026.html'), min_rows=30)
        self.assertEqual(rows[0], {'name': 'Jahmyr Gibbs', 'pos': 'RB', 'team': 'DET', 'adp': 1.5})
        self.assertEqual(rows[1]['name'], 'Bijan Robinson')
        self.assertEqual(rows[1]['team'], 'ATL')
        self.assertEqual(meta, {'drafts': 733, 'start': '2026-09-08', 'end': '2026-09-15'})

    def test_only_skill_positions_and_adp_ascending_fields(self):
        rows, _ = adp.parse_ffc(page('ffc2026.html'), min_rows=30)
        self.assertTrue(all(r['pos'] in ('QB', 'RB', 'WR', 'TE') for r in rows))

    def test_fewer_than_100_rows_raises(self):
        with self.assertRaises(ValueError):
            adp.parse_ffc(page('ffc2010.html'))


class NormalizeTest(unittest.TestCase):
    def test_initials(self):
        self.assertEqual(adp.normalize('D.J. Moore'), adp.normalize('DJ Moore'))

    def test_suffix(self):
        self.assertEqual(adp.normalize('Odell Beckham Jr.'), 'odell beckham')
        self.assertEqual(adp.normalize("Ja'Marr Chase"), 'jamarr chase')
        self.assertEqual(adp.normalize('Amon-Ra  St. Brown'), 'amonra st brown')
        self.assertEqual(adp.normalize('Marvin Harrison III'), 'marvin harrison')


def weekly_rec(name, pos, games):
    wk = [10.0] * games + [0.0] * (17 - games)
    return {'name': name, 'pos': pos, 'wk': wk, 'total': sum(wk)}


class MatchTest(unittest.TestCase):
    def row(self, name, pos='WR'):
        return {'name': name, 'pos': pos, 'team': 'X', 'adp': 10.0}

    def test_name_match_and_unmatched(self):
        weekly = {'A': weekly_rec('Odell Beckham', 'WR', 10)}
        matched, unmatched = adp.match(
            [self.row('Odell Beckham Jr.'), self.row('Nobody Real')], weekly, {})
        self.assertEqual([m['player_id'] for m in matched], ['A'])
        self.assertEqual([u['name'] for u in unmatched], ['Nobody Real'])

    def test_position_must_agree(self):
        weekly = {'A': weekly_rec('Pat Smith', 'RB', 10)}
        matched, unmatched = adp.match([self.row('Pat Smith', 'WR')], weekly, {})
        self.assertEqual((matched, len(unmatched)), ([], 1))

    def test_override_beats_name(self):
        weekly = {'A': weekly_rec('Pat Smith', 'WR', 16), 'B': weekly_rec('Patrick S', 'WR', 3)}
        matched, _ = adp.match([self.row('Pat Smith')], weekly, {('Pat Smith', 'WR'): 'B'})
        self.assertEqual(matched[0]['player_id'], 'B')

    def test_most_games_wins(self):
        weekly = {'A': weekly_rec('Pat Smith', 'WR', 3), 'B': weekly_rec('Pat Smith', 'WR', 15)}
        matched, _ = adp.match([self.row('Pat Smith')], weekly, {})
        self.assertEqual(matched[0]['player_id'], 'B')

    def test_player_with_no_stats_resolved_from_roster(self):
        roster = {'R1': {'name': 'Hurt Guy', 'pos': 'RB', 'weeks': 17}}
        matched, unmatched = adp.match([self.row('Hurt Guy', 'RB')], {}, {}, roster=roster)
        self.assertEqual(matched[0]['player_id'], 'R1')
        self.assertEqual(unmatched, [])

    def test_games_beat_roster_presence(self):
        weekly = {'A': weekly_rec('Pat Smith', 'WR', 12)}
        roster = {'A': {'name': 'Pat Smith', 'pos': 'WR', 'weeks': 5},
                  'B': {'name': 'Pat Smith', 'pos': 'WR', 'weeks': 17}}
        matched, _ = adp.match([self.row('Pat Smith')], weekly, {}, roster=roster)
        self.assertEqual(matched[0]['player_id'], 'A')


class SameNameTest(unittest.TestCase):
    def rows(self):
        return [{'name': 'Steve Smith', 'pos': 'WR', 'team': 'NYG', 'adp': 32.1},
                {'name': 'Steve Smith', 'pos': 'WR', 'team': 'CAR', 'adp': 36.0}]

    def weekly(self):
        return {'CAR1': weekly_rec('Steve Smith', 'WR', 16), 'NYG1': weekly_rec('Steve Smith', 'WR', 10)}

    def test_team_breaks_the_tie(self):
        teams = {'CAR1': 'CAR', 'NYG1': 'NYG'}
        matched, _ = adp.match(self.rows(), self.weekly(), {}, teams=teams)
        self.assertEqual({m['team']: m['player_id'] for m in matched}, {'NYG': 'NYG1', 'CAR': 'CAR1'})

    def test_team_alias_is_normalized(self):
        teams = {'A': 'LAR', 'B': 'LAC'}
        weekly = {'A': weekly_rec('Pat Smith', 'WR', 5), 'B': weekly_rec('Pat Smith', 'WR', 16)}
        row = {'name': 'Pat Smith', 'pos': 'WR', 'team': 'STL', 'adp': 5.0}
        matched, _ = adp.match([row], weekly, {}, teams=teams)
        self.assertEqual(matched[0]['player_id'], 'A')

    def test_no_team_info_falls_back_to_games(self):
        matched, _ = adp.match(self.rows(), self.weekly(), {})
        self.assertEqual({m['player_id'] for m in matched}, {'CAR1'})

    def test_override_with_team_beats_override_without(self):
        overrides = {('Steve Smith', 'WR'): 'CAR1', ('Steve Smith', 'WR', 'NYG'): 'NYG1'}
        matched, _ = adp.match(self.rows(), self.weekly(), overrides)
        self.assertEqual({m['team']: m['player_id'] for m in matched}, {'NYG': 'NYG1', 'CAR': 'CAR1'})


class OverridesTest(unittest.TestCase):
    def test_team_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'o.csv'
            p.write_text('adp_name,pos,team,nflverse_player_id\nA B,WR,NYG,00-2\nC D,RB,,00-3\n',
                         encoding='utf-8')
            self.assertEqual(adp.load_overrides(p), {('A B', 'WR', 'NYG'): '00-2', ('C D', 'RB'): '00-3'})

    def test_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'o.csv'
            p.write_text('adp_name,pos,nflverse_player_id\nPat S,WR,00-1\n', encoding='utf-8')
            self.assertEqual(adp.load_overrides(p), {('Pat S', 'WR'): '00-1'})
            self.assertEqual(adp.load_overrides(Path(d) / 'missing.csv'), {})


class Week1Test(unittest.TestCase):
    def test_earliest_week1_game(self):
        self.assertEqual(adp.week1_date(2010, schedule_path=FIX / 'nflverse' / 'games.csv'),
                         date(2010, 9, 9))


class CollectTest(unittest.TestCase):
    def run_collect(self, html, year, week1=date(2026, 9, 10)):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(adp, 'ADP_DIR', Path(d)), \
                mock.patch.object(adp, 'fetch', return_value=html), \
                mock.patch.object(adp, 'MIN_ROWS', 30), \
                mock.patch.object(adp, 'week1_date', return_value=week1):
            result = adp.collect(year)
            out = {p.name: p.read_text(encoding='utf-8') for p in Path(d).iterdir()}
        return result, out

    def test_writes_csv_and_sources(self):
        (rows, source), out = self.run_collect(page('ffc2026.html'), 2026)
        self.assertEqual(out['2026.csv'].splitlines()[0], 'name,pos,team,adp')
        self.assertEqual(out['2026.csv'].splitlines()[1], 'Jahmyr Gibbs,RB,DET,1.5')
        saved = json.loads(out['sources.json'])['2026']
        self.assertEqual(saved, source)
        self.assertEqual(source['site'], 'Fantasy Football Calculator')
        self.assertEqual(source['url'], 'https://fantasyfootballcalculator.com/adp/ppr/12-team/all/2026')
        self.assertEqual((source['drafts'], source['start'], source['end']),
                         (733, '2026-09-08', '2026-09-15'))
        self.assertEqual(source['week1'], '2026-09-10')
        self.assertTrue(source['after_kickoff'])

    def test_before_kickoff(self):
        (_, source), _ = self.run_collect(page('ffc2010.html'), 2010, week1=date(2010, 9, 9))
        self.assertFalse(source['after_kickoff'])

    def test_failure_records_null(self):
        with redirect_stdout(io.StringIO()):
            (result, out) = self.run_collect('<html>nothing</html>', 2012)
        self.assertEqual(result, (None, None))
        self.assertEqual(json.loads(out['sources.json']), {'2012': None})


if __name__ == '__main__':
    unittest.main()
