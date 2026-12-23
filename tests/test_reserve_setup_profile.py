# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Reserve work and elapsed-time accounting on a small physical
fixture (#575).
"""

from collections import Counter
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from flahax import measured_water, ratio_analysis_uncertainty, ratio_ph_refinement, ratio_search
from tests.test_performance_budgets import found_ratio
from tests.test_ratio_physical_uncertainty import physical_request
from tools import reserve_setup_profile as profile


def small_search():
    payload = physical_request()
    del payload['counted_mmol_l']
    payload.update(strength_range=[1.2, 2.2], scan_points=3, strength_tolerance=0.3)
    return payload


class ReserveProfileTests(unittest.TestCase):
    def test_nominal_failures_skip_setup_and_rebuild_is_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'small.json'
            target = Path(folder) / 'data' / 'timing.json'
            fixture.write_text(json.dumps(small_search()), encoding='utf-8')
            with (
                patch.dict(profile.search.EXAMPLES, reserve=str(fixture)),
                patch('sys.argv', ['profile', '--output', str(target)]),
                patch('platform.platform', return_value='test'),
                patch('subprocess.check_output', side_effect=['abc\n', b'']),
            ):
                runpy.run_path(profile.__file__, run_name='__main__')
            result = json.loads(target.read_text(encoding='utf-8'))
        self.assertEqual(result['revision'], 'abc')
        self.assertTrue(result['matched_ordinary'])
        stages = result['stages']
        self.assertEqual(stages['scan']['scenarios'], 2)
        self.assertEqual(stages['transition']['scenarios'], 0)
        self.assertEqual(stages['rebuild']['scenarios'], 1)
        self.assertEqual(result['scenarios'], 3)
        self.assertEqual(result['distinct_mixtures'], 2)
        self.assertEqual(result['distinct_water_inputs'], 1)
        self.assertEqual(
            sum(stage['total']['solves'] for stage in stages.values()), result['total']['solves']
        )
        self.assertGreater(result['times_ns']['adaptive'], 0)
        for row in stages.values():
            for name in ('setup', 'water', 'reconstruct'):
                self.assertEqual(row['calls'].get(name, 0), row['scenarios'])
        self.assertEqual(
            sum((Counter(s['times_ns']) for s in stages.values()), Counter()), result['times_ns']
        )

    def test_exclusive_setup_and_grid_times(self):
        def refine(solve_at, base, phases, limit):
            return solve_at(6), solve_at(6.1)

        candidate = profile._Candidate()
        with patch.object(profile, 'perf_counter_ns', side_effect=[0, 30, 32, 34, 44, 45, 60, 64]):
            candidate.begin()
            candidate.water_ns = 7
            candidate.times['water'] = 7
            states = candidate.grid(refine, lambda ph: ph, [6], [], 0)
        self.assertEqual(states, (6, 6.1))
        self.assertEqual(
            candidate.times, dict(water=7, setup=23, base=10, adaptive=15, grid_control=7)
        )
        self.assertEqual(candidate.calls, dict(setup=1, base=1, adaptive=1))

    def test_missing_or_overlapping_setup_and_incomplete_grid_are_rejected(self):
        candidate = profile._Candidate()
        candidate.begin()
        with self.assertRaisesRegex(ValueError, 'did not reach'):
            candidate.begin()
        with self.assertRaisesRegex(ValueError, 'setup'):
            candidate.check({'scenario_count': 1})
        candidate.start = None
        candidate.calls.update(water=1, reconstruct=1)
        with self.assertRaisesRegex(ValueError, 'coverage'):
            candidate.check(dict(scenario_count=1, planned_scenarios=2))
        with self.assertRaisesRegex(ValueError, 'grid'):
            candidate.check(
                dict(scenario_count=1, planned_scenarios=1, ph_refinement={'scenarios': []})
            )

    def test_failure_restores_all_hooks(self):
        hooks = [
            (measured_water, 'solve'),
            (ratio_analysis_uncertainty, 'report'),
            (ratio_analysis_uncertainty, 'reconstruct_products'),
            (ratio_ph_refinement, 'refine_ph'),
            (ratio_search, 'plan_ratio_recipe'),
        ]
        originals = [getattr(m, k) for m, k in hooks]
        with (
            patch.object(profile.search, '_trace', side_effect=RuntimeError('stop')),
            self.assertRaisesRegex(RuntimeError, 'stop'),
        ):
            profile._trace({}, {})
        self.assertEqual([getattr(m, k) for m, k in hooks], originals)

    def test_changed_result_even_with_passed_status_is_rejected(self):
        with (
            patch('flahax.planning_cli.execute', return_value=found_ratio()),
            patch.object(
                profile, '_trace', return_value=(found_ratio() | {'changed': True}, [], [], 0, 0)
            ),
            self.assertRaisesRegex(ValueError, 'changed'),
        ):
            profile._compare({})

    def test_missing_scenarios_cannot_be_published(self):
        result = found_ratio()
        candidate = profile._Candidate()
        for count, reason in ((1, 'Incomplete'), (0, 'timing')):
            row = dict(stage='scan', scenarios=count)
            with (
                self.subTest(count=count),
                patch('flahax.planning_cli.execute', return_value=result),
                patch.object(profile, '_trace', return_value=(result, [row], [candidate], 0, 0)),
                patch.object(profile.budgets, '_solver_counts'),
                patch.object(
                    profile.search,
                    '_report',
                    return_value={'stages': {'scan': {'scenarios': count}}},
                ),
                self.assertRaisesRegex(ValueError, reason),
            ):
                profile._compare({})
