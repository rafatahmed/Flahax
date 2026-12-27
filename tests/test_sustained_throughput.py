# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Small real process runs, progress boundaries and cleanup (#591)."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import multiprocessing
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

from flahax.progress import report, reporting
from tools import sustained_throughput as bench

growth = bench.growth


def tiny():
    payload = growth.cases()['scan-9']['ratio']
    payload.update(strength_range=[1, 1.1], scan_points=3, ph_range=[6.299, 6.301])
    return dict(ratio=payload)


class ThroughputTests(unittest.TestCase):
    def test_memory_units(self):
        with (
            patch.object(sys, 'platform', 'win32'),
            patch.object(growth, '_windows_memory', return_value=(4096, 3072)),
        ):
            self.assertEqual(bench._memory(), dict(peak_bytes=4096, resident_bytes=3072))
        with (
            patch.object(sys, 'platform', 'linux'),
            patch.object(Path, 'read_text', return_value='10 2 1'),
            patch.object(bench.os, 'sysconf', create=True, return_value=4096),
            patch.object(growth, '_peak', return_value=16384),
        ):
            self.assertEqual(bench._memory(), dict(peak_bytes=16384, resident_bytes=8192))

    def test_invalid_counts_and_budget_rejection(self):
        for n, workers in [(1, 2), (2, 1), (10, 9), (2, True), (2.5, 2)]:
            with self.assertRaises(ValueError):
                bench.compare(['batch-1'], n, workers)
        with self.assertRaises(ValueError):
            bench.compare(['budget-1'], 2, 2)

    def test_listener_is_reset_even_after_failure(self):
        expected = dict(digest=growth._digest('ok'), progress=growth._digest([('step', 1, 1)]))
        outer = []

        def run(case):
            report('step', 1, 1)
            if case == 'fail':
                raise ValueError('forced')
            return case

        with (
            reporting(lambda *event: outer.append(event)),
            patch.object(growth, 'run', run),
            patch.object(bench, '_memory', return_value={}),
        ):
            self.assertEqual(bench._request('x', 'fail', expected)['error'], 'ValueError')
            changed = bench._request('x', 'ok', dict(expected, progress='different'))
            self.assertFalse(changed['verified'])
            self.assertTrue(changed['result_match'])
            self.assertFalse(bench._request('x', 'bad', expected)['verified'])
            self.assertTrue(bench._request('x', 'ok', expected)['verified'])
            report('outer')
        self.assertEqual(outer, [('outer', None, None)])

    @unittest.skipUnless(sys.platform in ('win32', 'linux'), 'native RSS needed')
    def test_modes_use_same_order_and_separate_warmups(self):
        a = tiny()
        b = dict(ratio=dict(a['ratio'], scan_points=4))
        with (
            patch.object(growth, 'cases', return_value={'a': a, 'b': b}),
            redirect_stdout(StringIO()),
        ):
            result = bench.compare(['a', 'b'], 3, 2)
        self.assertNotEqual(
            result['controls']['a']['progress'], result['controls']['b']['progress']
        )
        for mode, n in [('isolated', 0), ('serial', 1), ('parallel', 2)]:
            run = result['runs'][mode]
            rows = run['requests']
            self.assertEqual([r['case'] for r in rows], ['a', 'b', 'a'])
            self.assertEqual([r['index'] for r in rows], [0, 1, 2])
            self.assertEqual(run['failures'], 0)
            self.assertAlmostEqual(run['verified_per_s'] * run['elapsed_s'], 3)
            self.assertIsNone(run['latency']['p90_s'])
            self.assertEqual(len(run['warmup']), 2 * n)
            self.assertTrue(all(r['resident_bytes'] > 0 and r['verified'] for r in rows))
            pids = {r['pid'] for r in rows}
            if n:
                self.assertEqual(len(pids), n)
                self.assertEqual(pids, {r['pid'] for r in run['warmup']})
            self.assertFalse(pids & {p.pid for p in multiprocessing.active_children()})

    @unittest.skipUnless(sys.platform in ('win32', 'linux'), 'native RSS needed')
    def test_failed_task_and_bad_warmup_release_processes(self):
        case = tiny()
        controls = {'x': bench._control(case)}
        prior = {p.pid for p in multiprocessing.active_children()}
        run = bench._measure(['x'], {'x': {}}, controls, 0)
        self.assertEqual(run['failures'], 1)
        self.assertEqual(run['verified_per_s'], 0)
        self.assertEqual(run['requests'][0]['error'], 'KeyError')
        controls['x']['digest'] = 'deliberately wrong'
        with self.assertRaisesRegex(ValueError, 'Warm-up'):
            bench._measure(['x'], {'x': case}, controls, 1)
        self.assertFalse({p.pid for p in multiprocessing.active_children()} - prior)

    def test_temp_catalogue_removed_on_control_error(self):
        files = []

        def refuse(case):
            path = Path(case['batch']['products'])
            files.append(path)
            self.assertEqual(len(json.loads(path.read_text(encoding='utf-8'))), 21)
            raise RuntimeError('control failed')

        with (
            patch.object(bench, '_control', refuse),
            self.assertRaisesRegex(RuntimeError, 'control failed'),
        ):
            bench.compare(['catalogue-21'], 2, 2)
        self.assertFalse(files[0].exists())

    def test_report_guards_and_failure_exit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'out.json'
            args = ['bench', '--requests', '2', '--output', str(path)]
            with (
                patch('sys.argv', args),
                patch.object(sys, 'platform', 'linux'),
                patch.object(bench, '_revision', side_effect=['a', 'b', 'a', 'a', 'a', 'a']),
                patch.object(
                    bench,
                    'compare',
                    side_effect=[
                        {},
                        dict(runs={'serial': dict(failures=1)}),
                        dict(runs={'serial': dict(failures=0)}),
                    ],
                ),
                patch('platform.processor', return_value='test'),
                patch('platform.platform', return_value='test'),
            ):
                with self.assertRaisesRegex(ValueError, 'Revision changed'):
                    bench.main()
                with self.assertRaisesRegex(SystemExit, 'Unverified'):
                    bench.main()
                self.assertEqual(json.loads(path.read_text())['runs']['serial']['failures'], 1)
                args[-1] = str(path.with_name('ok.json'))
                bench.main()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    runpy.run_path(bench.__file__, run_name='__main__')
