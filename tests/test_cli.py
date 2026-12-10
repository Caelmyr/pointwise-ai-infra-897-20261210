from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from json import loads
from unittest import TestCase

from clubpair.__main__ import arguments, main


class TestCommands(TestCase):
    def test_demo_returns_real_pair(self):
        stream = StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(['demo']), 0)
        data = loads(stream.getvalue())
        self.assertEqual(data['players'], ['A', 'E'])
        self.assertTrue(data['reopened'])
        self.assertTrue(data['seating']['counts_for_league'])

    def test_parser_disallows_duplicate_query_fields(self):
        with self.assertRaisesRegex(ValueError, 'distinct'):
            arguments(['board=Blue', 'board=Green'])

    def test_cli_fuzz_exit_reports_exact_totals(self):
        stream = StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(['fuzz', '--games', '19', '--chunks', '13']), 0)
        result = loads(stream.getvalue())
        self.assertEqual(result['games'], 19)
        self.assertTrue(result['exact'])

    def test_cli_presents_json_for_invalid_sample_size(self):
        stream = StringIO()
        with redirect_stderr(stream):
            self.assertEqual(main(['bench', '--games', '0']), 2)
        self.assertIn('samples', loads(stream.getvalue())['error'])
