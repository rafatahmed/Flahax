# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Newton work and recovery at fixed composition (#597)."""

from collections import Counter
import sys
import unittest
from unittest.mock import patch

from flahax import aqueous_model as model
from tests.test_ph_warm_start import TOTALS


class NewtonWorkTests(unittest.TestCase):
    def test_accepted_trials_are_not_evaluated_twice(self):
        seed = model.solve(TOTALS, 6.3)
        calls = Counter()
        points = []

        def observe(frame, event, result):
            if event != 'call' or frame.f_globals is not vars(model):
                return
            name = frame.f_code.co_name
            calls[name] += 1
            if name == 'evaluate':
                points.append(frame.f_locals['x'])

        previous = sys.getprofile()
        try:
            sys.setprofile(observe)
            state = model.solve(TOTALS, 6.31, start=seed)
        finally:
            sys.setprofile(previous)
        self.assertGreater(calls['linear'], 0)
        self.assertEqual(calls['_damped_step'], 0)
        # A line search passes its accepted vector to the next
        # iteration. Hold references so object IDs cannot be reused.
        self.assertGreaterEqual(len(points), state.iterations)
        self.assertEqual(len(points), len({id(x) for x in points}))
        self.assertEqual(calls['jacobian'], calls['linear'])
        self.assertGreater(state.iterations, calls['jacobian'])

    def test_damped_recovery_after_an_accepted_step(self):
        original = model.linear
        calls = 0

        def stall_second(matrix, rhs):
            nonlocal calls
            calls += 1
            if calls == 2:
                return [0.0] * len(rhs)
            return original(matrix, rhs)

        with (
            patch.object(model, 'linear', stall_second),
            patch.object(model, '_damped_step', wraps=model._damped_step) as damped,
        ):
            state = model._solve(TOTALS, 6.3)
        self.assertEqual(damped.call_count, 1)
        cold = model.solve(TOTALS, 6.3)
        self.assertAlmostEqual(state.charge_balance, cold.charge_balance, delta=1e-12)
        for name, value in cold.saturation_indices.items():
            self.assertAlmostEqual(state.saturation_indices[name], value, delta=1e-9)

    def test_failed_seed_discards_accepted_trial_before_cold_retry(self):
        seed = model.solve(TOTALS, 6.3)
        cold = model.solve(TOTALS, 6.31)
        original = model.linear
        calls = 0

        def fail_second(matrix, rhs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise model.DeliveryError('nonconvergent', 'forced after first step')
            return original(matrix, rhs)

        with (
            patch.object(model, 'linear', fail_second),
            patch.object(model, '_solve', wraps=model._solve) as attempts,
        ):
            recovered = model.solve(TOTALS, 6.31, start=seed)
        self.assertEqual(attempts.call_count, 2)
        self.assertIsNone(attempts.call_args.kwargs.get('start'))
        self.assertEqual(recovered, cold)

    def test_changing_active_set_rebuilds_the_mass_balance(self):
        totals = {'Ca+2': 0.001, 'CO3-2': 0.001}
        phases = ('Calcite',)
        solid = model.solve(totals, 8, phases=phases)
        self.assertGreater(solid.precipitated['Calcite'], 0)
        dissolved = model.solve(totals, 5, phases=phases, start=solid)
        self.assertEqual(dissolved.precipitated, {})
        self.assertLess(dissolved.saturation_indices['Calcite'], 0)
        for state in (solid, dissolved):
            self.assertLess(state.numerical_diagnostics['maximum_relative_balance'], 1e-9)
