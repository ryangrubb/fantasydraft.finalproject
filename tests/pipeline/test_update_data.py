import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from pipeline import update_data


class ParseSeasonsTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(update_data.parse_seasons('2014'), [2014])
        self.assertEqual(update_data.parse_seasons('2010-2012'), [2010, 2011, 2012])
        self.assertEqual(update_data.parse_seasons('2016, 2014-2015'), [2014, 2015, 2016])


class MissingAdpModuleTest(unittest.TestCase):
    def test_exits_nonzero_with_message_when_adp_is_missing(self):
        with mock.patch.dict('sys.modules', {'pipeline.adp': None}):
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


if __name__ == '__main__':
    unittest.main()
