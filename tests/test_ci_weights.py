# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""CI shard weights come from measured job logs, not from hand edits.

Audit 2026-12-02, issue #421: the weights were from before the solver became faster and new
tests had none, so one shard ran more than twice as long as another.
"""

import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest import mock

from tools import ci_parallel, ci_weights

IDS = [
    'tests.test_a.SmallTests.test_one',
    'tests.test_a.SmallTests.test_two',
    'tests.test_a.SlowTests.test_long',
    'tests.test_a.SlowTests.test_short',
]


def line(first, count, seconds, passed=True):
    return f'2026-12-03T09:00:00.1Z {first}: {count} tests, {seconds}s, passed={passed}\r\n'


class MeasuredTimeTests(unittest.TestCase):
    def test_a_group_time_is_shared_among_its_tests(self):
        text = line(IDS[0], 2, 8.0) + line(IDS[2], 1, 130.5) + line(IDS[3], 1, 3.0)
        self.assertEqual(
            ci_weights.times(text, IDS), {IDS[0]: 4.0, IDS[1]: 4.0, IDS[2]: 130.5, IDS[3]: 3.0}
        )

    def test_a_module_run_as_one_group_covers_the_module(self):
        self.assertEqual(ci_weights.times(line(IDS[0], 4, 8.0), IDS), dict.fromkeys(IDS, 2.0))

    def test_a_group_that_does_not_match_the_inventory_is_refused(self):
        for text in (line(IDS[0], 3, 1.0), line('tests.test_a.GoneTests.test_x', 1, 1.0)):
            with self.subTest(text), self.assertRaisesRegex(ValueError, 'inventory'):
                ci_weights.times(text, IDS)

    def test_a_failed_group_is_not_a_measurement(self):
        self.assertEqual(ci_weights.times(line(IDS[0], 2, 8.0, passed=False), IDS), {})


class WeightTests(unittest.TestCase):
    def test_platforms_are_averaged_and_only_slow_classes_list_their_tests(self):
        fast = {IDS[0]: 1.0, IDS[1]: 2.0, IDS[2]: 100.0, IDS[3]: 10.0}
        slow = {IDS[0]: 3.0, IDS[1]: 2.0, IDS[2]: 200.0, IDS[3]: 30.0}
        self.assertEqual(
            ci_weights.weights([fast, slow]),
            {
                'tests.test_a.SlowTests': 170.0,
                IDS[2]: 150.0,
                IDS[3]: 20.0,
                'tests.test_a.SmallTests': 4.0,
            },
        )

    def test_a_class_is_listed_by_test_exactly_where_the_runner_would_split_it(self):
        at = {IDS[0]: float(ci_parallel.SPLIT_ABOVE)}
        self.assertEqual(list(ci_weights.weights([at])), ['tests.test_a.SmallTests'])


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.output = self.root / 'weights.json'

    def log(self, name, text):
        path = self.root / name
        path.write_text(text, encoding='utf-8')
        return str(path)

    def run_main(self, *argv):
        suite = unittest.TestSuite(
            [mock.Mock(spec=unittest.TestCase, id=lambda n=n: n) for n in IDS]
        )
        with (
            mock.patch.object(ci_weights, 'collect', return_value=suite),
            mock.patch.object(ci_weights, 'flatten', lambda value: iter(value)),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return ci_weights.main([*argv, '--output', str(self.output)])

    def test_the_shards_of_one_platform_are_joined_and_written(self):
        first = self.log('0.log', line(IDS[0], 2, 8.0))
        second = self.log('1.log', line(IDS[2], 1, 5.0) + line(IDS[3], 1, 3.0))
        self.assertEqual(self.run_main('--platform', first, second), 0)
        raw = self.output.read_bytes()
        self.assertNotIn(b'\r', raw)
        self.assertEqual(
            json.loads(raw), {'tests.test_a.SlowTests': 8.0, 'tests.test_a.SmallTests': 8.0}
        )

    def test_an_incomplete_or_doubled_measurement_writes_nothing(self):
        partial = self.log('0.log', line(IDS[0], 2, 8.0))
        for argv, message in (
            (['--platform', partial], 'not measured'),
            (['--platform', partial, partial], 'twice'),
        ):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.run_main(*argv)
        self.assertFalse(self.output.exists())

    def test_tests_newer_than_the_run_are_left_out_only_when_named(self):
        partial = self.log('0.log', line(IDS[0], 2, 8.0))
        with self.assertRaisesRegex(ValueError, 'not measured'):
            self.run_main('--platform', partial, '--unmeasured', 'tests.test_a.SlowTests.test_l')
        self.assertEqual(
            self.run_main('--platform', partial, '--unmeasured', 'tests.test_a.SlowTests.'), 0
        )
        self.assertEqual(json.loads(self.output.read_text()), {'tests.test_a.SmallTests': 8.0})

    def test_the_script_describes_itself(self):
        with (
            mock.patch('sys.argv', ['ci_weights.py', '--help']),
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as raised,
        ):
            runpy.run_path(str(Path(ci_weights.__file__)), run_name='__main__')
        self.assertEqual(raised.exception.code, 0)


if __name__ == '__main__':
    unittest.main()
