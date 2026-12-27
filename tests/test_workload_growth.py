# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Workload controls, scenario accounting and sample isolation (#590)."""

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import ctypes
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.test_performance_budgets import found_ratio, ready_batch, with_solve
from tools import workload_growth as growth


class GrowthTests(unittest.TestCase):
    def test_controls_and_one_factor_changes(self):
        cases = growth.cases()
        self.assertEqual(cases, growth.cases())
        inputs = growth.budgets._search_inputs()
        self.assertEqual(cases['scan-33']['ratio'], inputs[growth.budgets.RATIO_SEARCH])
        self.assertEqual(cases['batch-1']['batch'], inputs[growth.budgets.SEARCH])
        reserve = growth.budgets.ROOT / growth.EXAMPLES['reserve']
        self.assertEqual(
            cases['reserve']['ratio'], json.loads(reserve.read_text(encoding='utf-8'))
        )
        for count in (1, 2, 4):
            self.assertEqual(cases[f'batch-{count}'], dict(cases['batch-1'], count=count))
        for size in (9, 33, 65):
            self.assertEqual(
                cases[f'scan-{size}']['ratio'], dict(cases['scan-33']['ratio'], scan_points=size)
            )
        previous = set()
        for size in (21, 25, 30):
            case = cases[f'catalogue-{size}']
            names = {p['name'] for p in case.pop('products')}
            self.assertEqual(case, cases['batch-1'])
            self.assertEqual(len(names), size)
            self.assertLess(previous, names)
            previous = names
        for n in (1, 3, 6):
            payload = deepcopy(cases[f'assay-{n}']['ratio'])
            factors = payload['uncertainty'].pop('product_element_factors')
            self.assertEqual(
                sum(
                    a != b
                    for row in factors.values()
                    if 'source' not in row
                    for a, b in row.values()
                ),
                n,
            )
            if n == 1:
                fixed = payload
            self.assertEqual(fixed, payload)
        cases['budget-1']['ratio']['uncertainty']['max_scenarios'] = 128
        self.assertEqual(cases['budget-1']['ratio'], cases['assay-6']['ratio'])
        with (
            patch.object(growth, 'load_library', return_value={'salts': []}),
            self.assertRaises(ValueError),
        ):
            growth.cases()

    def test_peak_units_and_native_failure(self):
        resource = Mock()
        resource.getrusage.return_value.ru_maxrss = 37
        with patch.dict(sys.modules, resource=resource):
            for name, expected in [('linux', 37 * 1024), ('darwin', 37)]:
                with patch.object(sys, 'platform', name):
                    self.assertEqual(growth._peak(), expected)
        with (
            patch.object(sys, 'platform', 'win32'),
            patch.object(ctypes, 'windll', create=True) as dll,
            patch.object(ctypes, 'WinError', create=True, return_value=OSError()),
        ):
            dll.kernel32.K32GetProcessMemoryInfo.return_value = 0
            with self.assertRaises(OSError):
                growth._peak()

    def test_counted_batch_and_two_independent_samples(self):
        case = growth.cases()['catalogue-21']
        case['count'] = 2
        paths = []

        def worker(command, input):
            data = json.loads(input)
            path = Path(data['batch']['products'])
            paths.append(path)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), case['products'])
            return json.dumps(growth._sample(data))

        with (
            patch.object(growth, 'run_batch', side_effect=with_solve(*[ready_batch()] * 6)),
            patch.object(growth.subprocess, 'check_output', worker),
        ):
            report = growth.measure(case, 2)
        self.assertEqual(report['work']['joint_evaluations'], 2)
        self.assertEqual(len(report['samples']), 2)
        self.assertFalse(paths[0].exists())
        self.assertNotIn('products', case['batch'])

    def test_reject_invalid_sample_and_unverified_work(self):
        for n in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                growth.measure({}, n)
        for delta in [
            dict(digest='different'),
            dict(peak_bytes=0),
            dict(seconds=float('nan')),
            dict(seconds=0),
        ]:
            sample = dict(digest='ok', peak_bytes=1, seconds=1)
            sample.update(delta)
            with (
                patch.object(growth, '_reference', return_value={'digest': 'ok'}),
                patch.object(growth.subprocess, 'check_output', return_value=json.dumps(sample)),
                self.assertRaises(ValueError),
            ):
                growth.measure({}, 1)
        with (
            patch.object(growth, 'execute', return_value={'status': 'incomplete'}),
            self.assertRaises(growth.budgets.SearchOutcomeError),
        ):
            growth._reference(growth.cases()['scan-9'])

    def test_scenario_totals_include_failed_candidates_and_rebuild(self):
        check = dict(
            status='passed',
            dimensions={'x': [0, 1]},
            failed_checks=[],
            assumptions={'max_scenarios': 4},
            required_scenarios=2,
            planned_scenarios=3,
            scenario_count=3,
        )
        result = found_ratio()
        result['recipe']['uncertainty_verification'] = check

        def search(*args):
            for _ in range(3):
                growth.ratio_search.plan_ratio_recipe()
            return result

        failed = deepcopy(result['recipe'])
        failed['uncertainty_verification'].update(status='failed', failed_checks=['limit'])
        with (
            patch.object(growth, 'execute', search),
            patch.object(
                growth.ratio_search,
                'plan_ratio_recipe',
                side_effect=with_solve(
                    {'rounded_verification': {'status': 'failed'}}, failed, result['recipe']
                ),
            ),
        ):
            report = growth._reference(growth.cases()['reserve'])
        self.assertEqual([r['status'] for r in report['scenarios']], ['failed', 'passed'])
        self.assertEqual(sum(r['completed'] for r in report['scenarios']), 6)
        with (
            patch.object(growth, 'execute', return_value=result),
            self.assertRaisesRegex(ValueError, 'rebuild'),
        ):
            growth._reference(growth.cases()['reserve'])
        for modified in (
            dict(scenario_count=2),
            dict(required_scenarios=4),
            dict(planned_scenarios=5, scenario_count=5),
        ):
            with self.assertRaises(ValueError):
                growth._scenarios(dict(check, **modified), False)
        with self.assertRaises(ValueError):
            growth._scenarios(check, True)

    def test_tiny_real_request_and_worker_entry_point(self):
        payload = growth.cases()['scan-9']['ratio']
        payload.update(scan_points=3, strength_range=[1, 1.1], ph_range=[6.299, 6.301])
        case = dict(ratio=payload)
        row = growth._reference(case)
        out = StringIO()
        with (
            patch('sys.stdin', StringIO(json.dumps(case))),
            patch('sys.argv', ['growth', '--sample']),
            redirect_stdout(out),
        ):
            runpy.run_path(growth.__file__, run_name='__main__')
        sample = json.loads(out.getvalue())
        self.assertEqual(row['digest'], sample['digest'])
        self.assertGreater(sample['peak_bytes'], 0)
        self.assertEqual(row['work']['strength_evaluations'], 3)

    def test_report_keeps_sampling_rejection_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'growth.json'
            argv = ['growth', '--output', str(path), '--case', 'assay-1', '--case', 'budget-1']
            with (
                patch('sys.argv', argv),
                patch.object(growth, '_revision', return_value='test'),
                patch.object(
                    growth.subprocess,
                    'check_output',
                    side_effect=lambda cmd, input: json.dumps(growth._sample(json.loads(input))),
                ),
                patch('platform.processor', return_value='test'),
                patch('platform.platform', return_value='test'),
                redirect_stdout(StringIO()),
            ):
                growth.main()
            report = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(list(report['results']), ['assay-1'])
            self.assertEqual(report['results']['assay-1']['status'], 'passed')
            rejected = report['rejected']['budget-1']['scenarios'][0]
            self.assertEqual(rejected['completed'], 0)
            self.assertGreater(rejected['required'], rejected['cap'])
            with (
                patch('sys.argv', argv),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit),
            ):
                growth.main()
            argv[2] = str(path.with_name('other.json'))
            with (
                patch('sys.argv', argv),
                patch.object(growth, '_revision', side_effect=['old', 'new']),
                patch.object(
                    growth, 'measure', return_value=dict(status='passed', work={}, samples=[])
                ),
                redirect_stdout(StringIO()),
                self.assertRaisesRegex(ValueError, 'changed'),
            ):
                growth.main()
