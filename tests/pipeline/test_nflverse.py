import csv
import tempfile
import unittest
from pathlib import Path

from pipeline import nflverse

FIX = Path(__file__).resolve().parents[1] / 'fixtures' / 'nflverse'
STATS = {y: FIX / f'stats_player_week_{y}.csv' for y in (2010, 2024)}
ROSTER = {y: FIX / f'roster_weekly_{y}.csv' for y in (2010, 2024)}
SCHEDULE = FIX / 'games.csv'


def raw_rows(year):
    with open(STATS[year], newline='') as f:
        return list(csv.DictReader(f))


class WeeklyPprTest(unittest.TestCase):
    def test_shape_and_rounding(self):
        w = nflverse.weekly_ppr(2024, path=STATS[2024])
        self.assertTrue(w)
        for rec in w.values():
            self.assertEqual(len(rec['wk']), 17)
            self.assertEqual(rec['total'], round(sum(rec['wk']), 1))
            for v in rec['wk']:
                self.assertEqual(v, round(v, 1))

    def test_only_skill_positions(self):
        raw = {r['position'] for r in raw_rows(2024)}
        self.assertTrue(raw - set(nflverse.POSITIONS), 'fixture must contain non-skill rows')
        w = nflverse.weekly_ppr(2024, path=STATS[2024])
        self.assertEqual({p['pos'] for p in w.values()} - set(nflverse.POSITIONS), set())
        nonskill = {r['player_id'] for r in raw_rows(2024) if r['position'] not in nflverse.POSITIONS}
        self.assertFalse(nonskill & set(w))

    def test_week_18_and_postseason_excluded(self):
        rows = raw_rows(2024)
        self.assertTrue(any(r['season_type'] == 'POST' for r in rows))
        self.assertTrue(any(r['season_type'] == 'REG' and r['week'] == '18' for r in rows))
        w = nflverse.weekly_ppr(2024, path=STATS[2024])
        expected = {}
        for r in rows:
            if r['season_type'] == 'REG' and int(r['week']) <= 17 and r['position'] in nflverse.POSITIONS:
                expected[r['player_id']] = expected.get(r['player_id'], 0) + float(r['fantasy_points_ppr'] or 0)
        self.assertEqual(set(w), set(expected))
        for pid, rec in w.items():
            self.assertAlmostEqual(rec['total'], expected[pid], delta=0.11)

    def test_missing_weeks_are_zero(self):
        w = nflverse.weekly_ppr(2024, path=STATS[2024])
        played = {}
        for r in raw_rows(2024):
            if r['season_type'] == 'REG':
                played.setdefault(r['player_id'], set()).add(int(r['week']))
        checked = 0
        for pid, rec in w.items():
            for wk in range(1, 18):
                if wk not in played[pid]:
                    self.assertEqual(rec['wk'][wk - 1], 0.0)
                    checked += 1
        self.assertGreater(checked, 0, 'fixture must include a player with a missing week')

    def test_known_player_week(self):
        w = nflverse.weekly_ppr(2010, path=STATS[2010])
        rec = next(r for r in raw_rows(2010)
                   if r['season_type'] == 'REG' and r['week'] == '1' and r['position'] == 'QB')
        got = w[rec['player_id']]
        self.assertEqual(got['name'], rec['player_display_name'])
        self.assertEqual(got['wk'][0], round(float(rec['fantasy_points_ppr']), 1))


class ReplacementTest(unittest.TestCase):
    def test_picks_ranks(self):
        weekly = {}
        for pos, n in (('QB', 20), ('RB', 40), ('WR', 50), ('TE', 20)):
            for i in range(n):
                weekly[f'{pos}{i}'] = {'name': 'x', 'pos': pos, 'wk': [], 'total': 1000.0 - i * 10}
        r = nflverse.replacement(weekly, 17)
        # rank 13 -> index 12 -> 880, rank 25 -> 760, rank 31 -> 700
        self.assertAlmostEqual(r['QB'], 880 / 17)
        self.assertAlmostEqual(r['RB'], 760 / 17)
        self.assertAlmostEqual(r['WR'], 700 / 17)
        self.assertAlmostEqual(r['TE'], 880 / 17)

    def test_ranks_by_total_not_insertion_order(self):
        weekly = {f'q{i}': {'name': 'x', 'pos': 'QB', 'wk': [], 'total': float(i)} for i in range(30)}
        weekly.update({f'r{i}': {'name': 'x', 'pos': 'RB', 'wk': [], 'total': float(i)} for i in range(30)})
        weekly.update({f'w{i}': {'name': 'x', 'pos': 'WR', 'wk': [], 'total': float(i)} for i in range(40)})
        weekly.update({f't{i}': {'name': 'x', 'pos': 'TE', 'wk': [], 'total': float(i)} for i in range(30)})
        r = nflverse.replacement(weekly, 10)
        self.assertAlmostEqual(r['QB'], 17 / 10)   # 13th best of 0..29
        self.assertAlmostEqual(r['RB'], 5 / 10)    # 25th best of 0..29
        self.assertAlmostEqual(r['WR'], 9 / 10)    # 31st best of 0..39
        self.assertAlmostEqual(r['TE'], 17 / 10)

    def test_real_fixture_has_all_positions(self):
        r = nflverse.replacement(nflverse.weekly_ppr(2024, path=STATS[2024]), 17)
        self.assertEqual(set(r), {'QB', 'RB', 'WR', 'TE'})


class ScheduleTest(unittest.TestCase):
    def test_bye_weeks(self):
        byes = nflverse.bye_weeks(2024, path=SCHEDULE)
        self.assertEqual(len(byes), 32)
        self.assertEqual(byes['KC'], 6)   # 2024 Chiefs bye
        self.assertEqual(byes['DET'], 5)
        for wk in byes.values():
            self.assertTrue(1 <= wk <= 17)

    def test_bye_weeks_uses_schedule_codes(self):
        byes = nflverse.bye_weeks(2010, path=SCHEDULE)
        self.assertIn('STL', byes)
        self.assertIn('OAK', byes)

    def test_completed_season_is_17(self):
        self.assertEqual(nflverse.last_completed_week(2024, schedule_path=SCHEDULE), 17)

    def test_partial_season(self):
        with open(SCHEDULE, newline='') as f:
            reader = csv.DictReader(f)
            header, rows = reader.fieldnames, list(reader)
        mid = [r for r in rows if r['season'] == '2024' and r['week'] == '10']
        mid[0]['home_score'] = mid[0]['away_score'] = ''   # one unplayed game: week 10 incomplete
        for r in rows:
            if r['season'] == '2024' and int(r['week']) >= 11:
                r['home_score'] = r['away_score'] = ''
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'games.csv'
            with open(p, 'w', newline='') as f:
                w = csv.DictWriter(f, header, lineterminator='\n')
                w.writeheader()
                w.writerows(rows)
            self.assertEqual(nflverse.last_completed_week(2024, schedule_path=p), 9)
            self.assertEqual(nflverse.last_completed_week(2010, schedule_path=p), 17)


class LastStatsWeekTest(unittest.TestCase):
    def test_full_season_is_17(self):
        self.assertEqual(nflverse.last_stats_week(2024, path=STATS[2024]), 17)

    def test_stats_file_lagging_the_schedule(self):
        with open(STATS[2024], newline='') as f:
            reader = csv.DictReader(f)
            header, rows = reader.fieldnames, list(reader)
        rows = [r for r in rows if int(r['week']) <= 12]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'stats.csv'
            with open(p, 'w', newline='') as f:
                w = csv.DictWriter(f, header, lineterminator='\n')
                w.writeheader()
                w.writerows(rows)
            self.assertEqual(nflverse.last_stats_week(2024, path=p), 12)


class PreseasonTeamTest(unittest.TestCase):
    def test_week_one_team(self):
        teams = nflverse.preseason_team(2024, path=ROSTER[2024])
        self.assertTrue(teams)
        with open(ROSTER[2024], newline='') as f:
            wk1 = [r for r in csv.DictReader(f) if r['week'] == '1' and r['game_type'] == 'REG']
        for r in wk1:
            self.assertEqual(teams[r['gsis_id']], r['team'])

    def test_old_codes_match_schedule(self):
        teams = nflverse.preseason_team(2010, path=ROSTER[2010])
        byes = nflverse.bye_weeks(2010, path=SCHEDULE)
        self.assertFalse(set(teams.values()) - set(byes))

    def test_week_two_rows_do_not_override(self):
        with open(ROSTER[2024], newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(any(r['week'] == '2' for r in rows))
        wk1 = {r['gsis_id']: r['team'] for r in rows if r['week'] == '1'}
        self.assertEqual(nflverse.preseason_team(2024, path=ROSTER[2024]), wk1)


class DownloadTest(unittest.TestCase):
    def test_existing_file_skips_network(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'x.csv').write_text('cached')
            p = nflverse.download('http://invalid.invalid/x.csv', cache_dir=d)
            self.assertEqual(p.read_text(), 'cached')


class FirstGameTeamTest(unittest.TestCase):
    def test_team_of_earliest_regular_season_row(self):
        rows = [r for r in raw_rows(2024)
                if r['season_type'] == 'REG' and r['position'] in nflverse.POSITIONS]
        expected = {}
        for r in sorted(rows, key=lambda r: int(r['week']), reverse=True):
            expected[r['player_id']] = r['team']  # earliest week written last
        got = nflverse.first_game_team(2024, path=STATS[2024])
        self.assertEqual(got, expected)
        self.assertTrue(got)


if __name__ == '__main__':
    unittest.main()
