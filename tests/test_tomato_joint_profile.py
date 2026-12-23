# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Exclusive work accounting for the fixed Tomato batch (#574)."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from flahax import aqueous_model, progress
from flahax.joint_solver import solve_joint_problem
from tests.test_joint_fit import controls, problem
from tests.test_performance_budgets import ready_batch

from tools import tomato_joint_profile as profile


class TomatoProfileTests(unittest.TestCase):
    def test_command_traces_small_real_search_and_checks_progress(self):
        def batch(options):
            self.assertEqual(options.water, 'ro')
            self.assertEqual(options.formula, profile.budgets.SEARCH_FORMULA)
            self.assertEqual(options.acid, [profile.budgets.SEARCH_ACID])
            p = problem()
            result = solve_joint_problem(p, {}, 0, **controls(p, max_iterations=2))
            diagnostics = result['diagnostics']
            return ready_batch(
                evaluations=diagnostics['evaluations'], iterations=diagnostics['iterationsUsed']
            )

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'data' / 'work.json'
            with (
                patch('sys.argv', ['profile', '--output', str(target)]),
                patch('flahax.batch_request.run_batch', side_effect=batch) as run,
                patch('subprocess.check_output', side_effect=['abc\n', b'']),
                patch('platform.platform', return_value='test'),
            ):
                runpy.run_path(profile.__file__, run_name='__main__')
            result = json.loads(target.read_text('utf-8'))
        self.assertEqual(run.call_count, 2)
        self.assertTrue(result['matched_ordinary'])
        self.assertEqual(result['revision'], 'abc')
        self.assertFalse(result['tracked_changes'])
        self.assertEqual(result['total']['joint_iterations'], result['progress_events'])
        self.assertGreater(result['total']['joint_evaluations'], result['total']['solves'])
        self.assertGreater(result['exclusive']['joint/finish']['solves'], 0)
        self.assertEqual(
            sum(r.get('solves', 0) for r in result['exclusive'].values()),
            result['total']['solves'],
        )

    def test_rejects_changed_batch_or_progress(self):
        for result, events in (
            (ready_batch() | {'extra': 1}, []),
            (ready_batch(), [('extra', None, None)]),
        ):
            with (
                self.subTest(events=events),
                patch.object(profile, '_batch', return_value=(ready_batch(), [])),
                patch.object(profile, '_measure', return_value=(result, events, {})),
                self.assertRaisesRegex(ValueError, 'batch result or progress'),
            ):
                profile.profile()

    def test_missing_owner_restores_instrumentation_and_progress(self):
        original = sys.getprofile(), aqueous_model._solve
        received = []
        with progress.reporting(lambda *event: received.append(event)):
            with (
                patch(
                    'flahax.batch_request.run_batch',
                    side_effect=lambda options: aqueous_model.solve({}, 7),
                ),
                self.assertRaisesRegex(ValueError, 'Unattributed'),
            ):
                profile._measure({'water': 'ro'})
            progress.report('after')
        self.assertEqual(received, [('after', None, None)])
        self.assertEqual((sys.getprofile(), aqueous_model._solve), original)

    def test_out_of_order_progress_cannot_verify_iterations(self):
        def batch(options):
            progress.report('pH and recipe search, iteration', 2, 10)
            return ready_batch()

        with (
            patch('flahax.batch_request.run_batch', batch),
            patch.object(profile.budgets, '_solver_counts'),
            self.assertRaisesRegex(ValueError, 'iteration sequence'),
        ):
            profile._measure({'water': 'ro'})

    def test_ignore_unrelated_events_but_reject_unowned_solves(self):
        rows = defaultdict(Counter)
        observe = profile._observe(rows, [])
        frame = SimpleNamespace(f_globals={}, f_code=aqueous_model._solve.__code__, f_back=None)
        observe(frame, 'call', None)
        frame.f_globals = vars(aqueous_model)
        observe(frame, 'c_call', None)
        self.assertEqual(rows, {})
        with self.assertRaisesRegex(ValueError, 'Unattributed'):
            observe(frame, 'call', None)

    def test_face_work_and_gradients_belong_to_the_innermost_operation(self):
        def frame(module, name, parent=None, **values):
            return SimpleNamespace(
                f_globals={'__name__': 'flahax.' + module},
                f_code=SimpleNamespace(co_name=name, co_qualname=name),
                f_locals=values,
                f_back=parent,
            )

        rows = defaultdict(Counter)
        attempts = []
        observe = profile._observe(rows, attempts)
        trial = frame('joint_active_set', 'whole_mix_trial', refine=True)
        face = frame('joint_active_set', '_face_direction', trial)
        observe(trial, 'call', None)
        observe(face, 'call', None)
        for parent in (face, trial, frame('joint_active_set', 'whole_mix_trial', refine=False)):
            observe(frame('joint_sensitivity', '_charge_gradient', parent), 'call', None)
        self.assertEqual(rows['joint/refinement/face'], dict(refinements=1, charge_gradients=1))
        self.assertEqual(rows['joint/refinement/trial'], dict(charge_gradients=1))
        self.assertEqual(rows['joint/whole_mix'], dict(charge_gradients=1))
        observe(trial, 'return', None)
        observe(face, 'call', None)
        observe(trial, 'return', object())
        self.assertEqual(
            attempts,
            [
                dict(returned_step=False, work=dict(refinements=1, charge_gradients=2)),
                dict(returned_step=True, work=dict(refinements=1)),
            ],
        )

    def test_solver_work_stays_with_the_nearest_operation(self):
        for module, name, path in (
            ('joint_solver', '_polish_direction', 'joint/polishing/single'),
            ('joint_polishing', 'block_polish_direction', 'joint/polishing/block'),
            ('calculated_ph', 'calculate_equilibrium_ph', 'outside/ph'),
            ('joint_workflow', 'joint_candidate', 'outside/candidate'),
            ('batch_summary', '_chemistry_and_ec', 'outside/summary'),
        ):
            with self.subTest(path=path):
                owner = SimpleNamespace(
                    f_globals={'__name__': 'flahax.' + module},
                    f_code=SimpleNamespace(co_qualname=name),
                )
                solve = SimpleNamespace(
                    f_globals=vars(aqueous_model),
                    f_code=aqueous_model._solve.__code__,
                    f_back=owner,
                )
                rows = defaultdict(Counter)
                observe = profile._observe(rows, [])
                observe(solve, 'call', None)
                observe(solve, 'return', None)
                observe(solve, 'call', None)
                observe(solve, 'return', SimpleNamespace(iterations=7))
                self.assertEqual(rows, {path: dict(solves=2, newton_iterations=7)})

    def test_parent_totals_include_nested_gradients_only_once(self):
        rows = {
            'joint/refinement/face': Counter(solves=2, refinements=1, charge_gradients=1),
            'joint/refinement/trial': Counter(solves=3, charge_gradients=2),
            'joint/search': Counter(solves=1),
            'outside/ph': Counter(solves=4),
        }
        totals = dict(solves=10, refinements=1, charge_gradients=3)
        parents = profile._reconcile(rows, totals)
        self.assertEqual(
            parents['joint/refinement'], dict(solves=5, refinements=1, charge_gradients=3)
        )
        self.assertEqual(parents['joint']['solves'], 6)
        self.assertEqual(parents['outside']['solves'], 4)
        self.assertEqual(rows['joint/refinement/face']['solves'], 2)

    def test_rejects_missing_and_double_counted_work(self):
        for observed in (0, 2):
            with (
                self.subTest(observed=observed),
                self.assertRaisesRegex(ValueError, 'joint_evaluations'),
            ):
                profile._reconcile(
                    {'joint/search': Counter(joint_evaluations=observed)}, {'joint_evaluations': 1}
                )
