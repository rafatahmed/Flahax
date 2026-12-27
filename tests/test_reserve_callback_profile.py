# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Check reserve callback attribution without the full example."""

from collections import Counter
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from flahax import aqueous_model as model, ratio_ph_refinement
from flahax.delivery_contracts import DeliveryError
from tests.test_reserve_setup_profile import small_search
from tools import reserve_callback_profile as profile


class CallbackTests(unittest.TestCase):
    def measure(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'small.json'
            target = Path(folder) / 'reports' / 'callbacks.json'
            fixture.write_text(json.dumps(small_search()), encoding='utf-8')
            with (
                patch.dict(profile.setup.search.EXAMPLES, reserve=str(fixture)),
                patch('sys.argv', ['profile', '--output', str(target)]),
                patch('platform.platform', return_value='test'),
                patch('subprocess.check_output', side_effect=['abc\n', b'']),
            ):
                runpy.run_path(profile.__file__, run_name='__main__')
            return json.loads(target.read_text(encoding='utf-8'))

    def test_exclusive_callbacks_and_nominal_early_exit(self):
        report = self.measure()
        self.assertTrue(report['matched_ordinary'])
        self.assertEqual(report['overhead_ns'], report['profiled_ns'] - report['ordinary_ns'])
        self.assertEqual(report['scenarios'], 3)
        self.assertEqual(report['stages']['transition']['scenarios'], 0)
        total = Counter()
        for stage in report['stages'].values():
            total['grid_control'] += stage['times_ns'].get('grid_control', 0)
            for kind, section in [('base', 'scenario_grid'), ('adaptive', 'scenario_refinement')]:
                row = stage['callbacks'][kind]
                counts = Counter(row['counts'])
                work = Counter(stage['work'].get(section, {}))
                times = row['exclusive_ns']
                self.assertEqual(sum(times.values()), stage['times_ns'].get(kind, 0))
                self.assertEqual(counts['lookups'], counts['callbacks'])
                self.assertEqual(counts['retries'], 0)
                self.assertEqual(counts['solves'], work['solves'])
                self.assertEqual(counts['attempted_iterations'], work['newton_iterations'])
                total.update(times)
        self.assertEqual(total, report['scenario_grid_exclusive_ns'])
        for name in ('newton', 'phase', 'lookup', 'grid_control'):
            self.assertGreater(total[name], 0)
        self.assertNotIn('range', vars(model))
        self.assertNotIn('min', vars(ratio_ph_refinement))

    def test_all_failed_warm_starts_retry_cold(self):
        solve = model._solve
        failures = []

        def fail(totals, ph, **kwargs):
            if kwargs.get('start') is not None:
                failures.append(ph)
                raise DeliveryError('nonconvergent', 'forced')
            return solve(totals, ph, **kwargs)

        with patch.object(model, '_solve', fail):
            report = self.measure()
        self.assertIs(model._solve, solve)
        self.assertTrue(report['matched_ordinary'])
        retries = 0
        for stage in report['stages'].values():
            for row in stage['callbacks'].values():
                counts = Counter(row['counts'])
                retries += counts['retries']
                self.assertEqual(counts['seeded'], counts['retries'])
                self.assertEqual(counts['solves'], counts['callbacks'] + counts['retries'])
                if counts['retries']:
                    self.assertGreater(counts['retry_iterations'], 0)
                    self.assertGreater(row['exclusive_ns']['retry_newton'], 0)
        self.assertGreater(retries, 0)
        self.assertEqual(len(failures), 2 * retries)

    def test_incomplete_or_overlapping_timing_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            profile._split(Counter(), {}, 1, 1)
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            profile._split(Counter(solver_ns=2), {}, 0, 1)

    def test_missing_candidate_and_unseeded_restart_are_rejected(self):
        stage = dict(
            candidates=1,
            scenarios=1,
            calls=Counter(base=2),
            times_ns=Counter(),
            work={'scenario_grid': dict(solves=2)},
        )
        report = dict(stages={'scan': stage})
        with self.assertRaisesRegex(ValueError, 'Unassigned'):
            profile._aggregate(report, [])
        base = Counter(callbacks=2, lookups=2, phase_passes=2, solves=2)
        with self.assertRaisesRegex(ValueError, 'unseeded'):
            profile._aggregate(report, [dict(base=base, adaptive=Counter())])

    def test_unrelated_minimum_and_phase_access_are_unchanged(self):
        observer = profile._Callbacks(model)
        self.assertEqual(observer.nearest([2, 1]), 1)
        table = profile._Phases({'example': 3}, observer)
        self.assertIn('example', table)
        self.assertEqual(table['example'], 3)

    def test_changed_iteration_hook_is_detected(self):
        observer = profile._Callbacks(model)
        observer.solve = model._solve
        observer.current = Counter()
        observer.attempts = 0
        with self.assertRaisesRegex(ValueError, 'Newton loop'):
            observer.attempt({}, 6)
