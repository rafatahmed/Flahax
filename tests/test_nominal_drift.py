# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Boundary crossings and cold recovery for the #593 experiment."""

import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from flahax import aqueous_model as model, ratio_ph_refinement as refinement
from flahax.delivery_contracts import DeliveryError
from flahax.ratio_verification import SI_GUARD
from tests.test_ph_warm_start import TOTALS, TOLERANCE
from tools import nominal_drift as drift

nominal = drift.nominal


def small_inputs():
    inputs = nominal.budgets._search_inputs()
    inputs[nominal.budgets.RATIO_SEARCH].update(
        strength_range=[1.40703125, 1.79296875], scan_points=3, strength_tolerance=0.2
    )
    return inputs


class DriftTests(unittest.TestCase):
    def test_real_crossings_straddle_zero_and_guard(self):
        guard = -0.3 - SI_GUARD

        def solve(ph, start=None):
            return model.solve(TOTALS, ph, start=start)

        for threshold, centre in [(0, 5.4731067673), (guard, 5.4294727199)]:
            grid = [centre - 1e-8, centre + 1e-8]
            cold, info = refinement.refine_ph(solve, grid, [drift.PHASE], guard)
            warm, other = refinement.refine_ph(
                refinement.warm_started(solve), grid, [drift.PHASE], guard
            )
            self.assertEqual(info, other)
            self.assertEqual(
                info['crossing_brackets'][drift.PHASE],
                [dict(threshold=threshold, ph_interval=grid)],
            )
            for ph in grid:
                a, b = cold[ph], warm[ph]
                self.assertAlmostEqual(a.charge_balance, b.charge_balance, delta=TOLERANCE)
                x, y = (s.saturation_indices[drift.PHASE] for s in (a, b))
                self.assertAlmostEqual(x, y, delta=TOLERANCE)
                for si in (x, y):
                    self.assertLess(abs(si - threshold), 1e-7)
                    self.assertEqual(si >= threshold, ph > centre)

    def test_retry_recovers_complete_cold_search(self):
        payload = small_inputs()[nominal.budgets.RATIO_SEARCH]
        original = model._solve
        cold = nominal._run(payload, False)

        def refuse(*args, **kwargs):
            if kwargs.get('start') is not None:
                raise DeliveryError('nonconvergent', 'forced warm failure')
            return original(*args, **kwargs)

        with patch.object(model, '_solve', refuse):
            retry, _ = drift._warm(payload)
        self.assertGreater(retry[1]['seeded'], 0)
        self.assertEqual(retry[1]['seeded'], retry[1]['fallbacks'])
        self.assertEqual(retry[0], cold[0])
        self.assertEqual(retry[2:], cold[2:])
        self.assertIs(model._solve, original)

    def test_pairing_and_replay_reject_mismatched_evidence(self):
        with self.assertRaisesRegex(ValueError, 'Unpaired'):
            drift._compare(({}, {}, {}, {}), ({}, {}, {}, {1: None}))

        def run(amount):
            return {}, {}, {1: {}}, {1: {'aqueous_totals_mol_kg': {'K+': amount}}}

        with self.assertRaisesRegex(ValueError, 'analytical totals'):
            drift._compare(run(0.001), run(0.002))
        a = model.solve(TOTALS, 6)
        b = model.solve(TOTALS, 6.1, start=a)
        states = {6: (None, a), 6.1: (a, b)}
        with self.assertRaisesRegex(ValueError, 'Replay'):
            drift._replay(states, 6.1, (1, 0, {}))
        states[6.1] = (b, b)
        with self.assertRaisesRegex(ValueError, 'seed'):
            drift._replay(states, 6.1, (1, 0, {}))

    def test_small_search_replays_observed_shift(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'out' / 'drift.json'
            with (
                patch.object(nominal.budgets, '_search_inputs', return_value=small_inputs()),
                patch('sys.argv', ['drift', '--output', str(target)]),
            ):
                runpy.run_path(drift.__file__, run_name='__main__')
            report = json.loads(target.read_text(encoding='utf-8'))
        for field in (
            'decisions_match',
            'crossings_match',
            'transitions_match',
            'doses_match',
            'rebuild_doses_match',
        ):
            self.assertTrue(report[field], field)
        self.assertEqual(report['search_status'], ['found', 'found'])
        self.assertEqual(report['points']['threshold_flips'], 0)
        self.assertLess(report['max_charge_residual_delta'], TOLERANCE)
        worst = report['cases']['worst']
        self.assertGreater(abs(worst['observed']['delta_si']), TOLERANCE)
        self.assertLess(abs(worst['continued']['delta_si']), TOLERANCE)
        self.assertLess(abs(worst['common_strength']['delta_si']), TOLERANCE)
        for case in report['cases'].values():
            for key in ('cold', 'warm'):
                row = case['observed'][key]
                self.assertLess(abs(row['recomputation_error']), 1e-12)
                self.assertEqual(row['precipitated'], {})
