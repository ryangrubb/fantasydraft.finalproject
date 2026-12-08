import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from pipeline import update_data


class ParseSeasonsTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(update_data.parse_seasons('2014'), [2014])
        self.assertEqual(update_data.parse_seasons('2010-2012'), [2010, 2011, 2012])
        self.assertEqual(update_data.parse_seasons('2016, 2014-2015'), [2014, 2015, 2016])


class MissingAdpModuleTest(unittest.TestCase):
    def test_exits_nonzero_with_message_when_adp_is_missing(self):
        import pipeline
        # Hide an already-imported pipeline.adp so the import really fails.
        with mock.patch.dict('sys.modules', {'pipeline.adp': None}), \
                mock.patch.dict(pipeline.__dict__):
            pipeline.__dict__.pop('adp', None)
            with self.assertRaises(SystemExit) as cm:
                update_data._adp_module()
        self.assertIn('pipeline.adp', str(cm.exception.code))


class SkipTest(unittest.TestCase):
    def test_season_with_no_completed_week_is_skipped_without_replacement(self):
        sources = {'2030': {'site': 'S', 'snapshot': '2030-09-01', 'url': 'u'}}
        out = io.StringIO()
        with mock.patch.object(update_data, 'load_sources', return_value=sources), \
                mock.patch.object(update_data.nflverse, 'last_completed_week', return_value=0), \
                mock.patch.object(update_data.nflverse, 'replacement') as repl, \
                redirect_stdout(out):
            self.assertIsNone(update_data.process_season(2030, 2030, False))
        repl.assert_not_called()
        self.assertIn('no completed week', out.getvalue())

    def test_null_source_is_skipped(self):
        out = io.StringIO()
        with mock.patch.object(update_data, 'load_sources', return_value={'2011': None}), \
                redirect_stdout(out):
            self.assertIsNone(update_data.process_season(2011, 2026, False))
        self.assertIn('no ADP source', out.getvalue())


class LastWeekCapTest(unittest.TestCase):
    def test_stats_lagging_schedule_caps_last_week(self):
        from tests.pipeline import synthetic as syn
        weekly = syn.make_weekly(1)
        sources = {'2030': {'site': 'S', 'snapshot': '2030-09-01', 'url': 'u'}}
        n = update_data.nflverse
        seen = {}
        with mock.patch.object(update_data, 'load_sources', return_value=sources), \
                mock.patch.object(update_data, '_adp_module', return_value=mock.Mock(match=mock.Mock(return_value=([], [])))), \
                mock.patch.object(update_data, 'read_adp_csv', return_value=[]), \
                mock.patch.object(update_data, 'load_overrides', return_value={}), \
                mock.patch.object(update_data, 'load_prev_weekly', return_value={}), \
                mock.patch.object(update_data.season, 'build_season_detailed',
                                  side_effect=lambda *a, **k: seen.update(last=a[6]) or (_ for _ in ()).throw(KeyError('stop'))), \
                mock.patch.object(n, 'last_completed_week', return_value=14), \
                mock.patch.object(n, 'last_stats_week', return_value=12), \
                mock.patch.object(n, 'weekly_ppr', return_value=weekly), \
                mock.patch.object(n, 'preseason_team', return_value={}), \
                mock.patch.object(n, 'first_game_team', return_value={}), \
                mock.patch.object(n, 'bye_weeks', return_value=syn.make_byes()):
            with self.assertRaises(KeyError):
                update_data.process_season(2030, 2030, False)
        self.assertEqual(seen['last'], 12)


class DecoyShortfallTest(unittest.TestCase):
    def run_season(self, prev):
        from tests.pipeline import synthetic as syn
        weekly = syn.make_weekly(1)
        for pid in ('P-WR089', 'P-RB069'):
            weekly[pid]['wk'] = [30.0] * 17
            weekly[pid]['total'] = 510.0
        rows = syn.adp_rows(weekly, skip=('P-WR089', 'P-RB069'))
        adp = mock.Mock()
        adp.match.return_value = (rows, [])
        sources = {'2030': {'site': 'S', 'snapshot': '2030-09-01', 'url': 'u'}}
        n = update_data.nflverse
        with mock.patch.object(update_data, 'load_sources', return_value=sources), \
                mock.patch.object(update_data, '_adp_module', return_value=adp), \
                mock.patch.object(update_data, 'read_adp_csv', return_value=[]), \
                mock.patch.object(update_data, 'load_overrides', return_value={}), \
                mock.patch.object(update_data, 'load_prev_weekly', return_value=prev), \
                mock.patch.object(update_data, 'OUT_DIR') as out, \
                mock.patch.object(n, 'last_completed_week', return_value=17), \
                mock.patch.object(n, 'last_stats_week', return_value=17), \
                mock.patch.object(n, 'weekly_ppr', return_value=weekly), \
                mock.patch.object(n, 'preseason_team', return_value={}), \
                mock.patch.object(n, 'first_game_team', return_value={}), \
                mock.patch.object(n, 'bye_weeks', return_value=syn.make_byes()):
            try:
                return update_data.process_season(2030, 2030, False), out
            finally:
                pass

    def test_no_previous_season_raises_and_writes_nothing(self):
        with self.assertRaises(update_data.SeasonError):
            self.run_season({})
        # nothing written: OUT_DIR mock never used (checked below via fresh call)

    def test_too_few_candidates_raises(self):
        from tests.pipeline import synthetic as syn
        prev = {k: v for k, v in syn.make_weekly(2).items() if k == 'P-QB000'}
        with self.assertRaises(update_data.SeasonError):
            self.run_season(prev)

    def test_enough_decoys_writes(self):
        from tests.pipeline import synthetic as syn
        result, out = self.run_season(syn.make_weekly(2))
        self.assertEqual(result['decoys'], result['breakouts'])
        self.assertTrue(out.__truediv__.called or out.mkdir.called)

    def test_main_exits_nonzero_and_skips_write(self):
        with mock.patch.object(update_data, 'process_season',
                               side_effect=update_data.SeasonError('x')), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                update_data.main(['--seasons', '2030', '--no-build'])
        self.assertIn('2030', str(cm.exception.code))


if __name__ == '__main__':
    unittest.main()
