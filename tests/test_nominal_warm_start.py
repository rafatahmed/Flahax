# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Paired nominal pH comparison and solver fallback (#573)."""

import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from flahax import aqueous_model, ratio_ph_refinement, ratio_search, ratio_verification
from flahax.delivery_contracts import DeliveryError
from tests.test_ph_warm_start import TOTALS, TOLERANCE
from tools import nominal_warm_start as diagnostic
from tools import performance_budgets as budgets


class NominalWarmStartTests(unittest.TestCase):
    def test_real_crossing_and_separate_rebuild(self):
        inputs = budgets._search_inputs()
        inputs[budgets.RATIO_SEARCH].update(
            strength_range=[1.40703125, 1.79296875], scan_points=3, strength_tolerance=0.2
        )
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'data' / 'pair.json'
            with (
                patch.object(budgets, '_search_inputs', return_value=inputs),
                patch('sys.argv', ['diagnostic', '--output', str(target)]),
            ):
                runpy.run_path(diagnostic.__file__, run_name='__main__')
            report = json.loads(target.read_text(encoding='utf-8'))
        self.assertEqual(report['candidate_calls'], [4, 4])
        self.assertEqual(report['selected_mmol_l'], [1.6, 1.6])
        for key in (
            'candidate_order',
            'grids',
            'crossings',
            'coverage',
            'rounded',
            'selection',
            'brackets',
        ):
            self.assertTrue(report['same'][key], key)
        self.assertGreater(report['cold']['crossings'], 0)
        self.assertGreater(report['cold']['root_solves'], 0)
        self.assertEqual(report['warm']['grid_solves'], report['warm']['points'])
        self.assertEqual(report['warm']['seeded'], report['points']['paired_points'] - 4)
        self.assertEqual(report['points']['threshold_flips'], 0)
        self.assertEqual(report['points']['si']['worst']['phase'], 'Hydroxylapatite')
        self.assertEqual(report['points']['si']['worst']['strength_mmol_l'], 1.79296875)
        self.assertLess(report['warm']['newton_iterations'], report['cold']['newton_iterations'])
        self.assertIn(
            'recipe.rounded_verification.charge_residuals_mol_kg[]', report['changed_fields']
        )

    def test_rejects_nonfinite_or_unpaired_phases(self):
        grid = {(1, False): {6.3: (0, 0, {'a': 0})}}
        for si in ({'a': float('nan')}, {'b': 0}):
            with self.assertRaises(ValueError):
                diagnostic._compare_points(grid, {(1, False): {6.3: (0, 0, si)}}, -0.3)

    def test_rebuild_and_scan_points_are_never_paired_with_each_other(self):
        grid = {6.3: (0, 0, {'phase': 1})}
        report = diagnostic._compare_points({(1, False): grid}, {(1, True): grid}, -0.3)
        self.assertEqual(report['paired_points'], 0)

    def test_unreconciled_trace_or_missing_seeds_are_rejected(self):
        payload = budgets._search_inputs()[budgets.RATIO_SEARCH]
        payload.update(strength_range=[1, 1.2], scan_points=3, ph_range=[6.299, 6.301])
        with (
            patch.object(diagnostic, '_seeded', side_effect=lambda solve, work: solve),
            self.assertRaisesRegex(ValueError, 'cold first point'),
        ):
            diagnostic._run(payload, True)
        result = {
            'status': 'found',
            'recipe': {'rounded_verification': {'status': 'passed'}},
            'evaluation_count': 1,
            'evaluations': [{'strength_mmol_l': 1}],
        }
        with (
            patch('flahax.planning_cli.execute', return_value=result),
            self.assertRaisesRegex(ValueError, 'trace'),
        ):
            diagnostic._run(payload, False)

    def test_changing_totals_cannot_reuse_a_seed(self):
        totals = TOTALS.copy()
        with budgets.counted_search_work() as work:
            seeded = diagnostic._seeded(lambda ph: ratio_verification.solve(totals, ph), work)
            seeded(6.2)
            totals['K+'] *= 2
            with self.assertRaisesRegex(ValueError, 'different totals'):
                seeded(6.3)

    def test_missing_candidate_grid_restores_hooks(self):
        refine = ratio_ph_refinement.refine_ph
        solve = aqueous_model._solve
        with (
            patch.object(ratio_search, 'plan_ratio_recipe', return_value={}),
            self.assertRaisesRegex(ValueError, 'one nominal grid'),
        ):
            diagnostic.compare()
        self.assertIs(ratio_ph_refinement.refine_ph, refine)
        self.assertIs(aqueous_model._solve, solve)

    def test_disconnected_callback_cannot_pass_for_a_warm_solve(self):
        with self.assertRaisesRegex(ValueError, 'bypassed'):
            diagnostic._seeded(lambda ph: None, {'solves': 0})(6.3)
        self.assertIs(ratio_verification.solve, aqueous_model.solve)

    def test_nonconvergent_seed_retries_cold_and_restores_hooks(self):
        original = aqueous_model._solve
        attempts = []

        def fail_seed(*args, **kwargs):
            seeded = kwargs.get('start') is not None
            attempts.append(seeded)
            if seeded:
                raise DeliveryError('nonconvergent', 'forced')
            return original(*args, **kwargs)

        cold = aqueous_model.solve(TOTALS, 6.3)
        with (
            patch.object(aqueous_model, '_solve', fail_seed),
            budgets.counted_search_work() as work,
        ):
            seeded = diagnostic._seeded(lambda ph: ratio_verification.solve(TOTALS, ph), work)
            seeded(6.2)
            self.assertEqual(seeded(6.3), cold)
            self.assertEqual(work['fallbacks'], 1)
        self.assertEqual(attempts, [False, True, False])
        self.assertIs(aqueous_model._solve, original)
        self.assertIs(ratio_verification.solve, aqueous_model.solve)

    def test_threshold_flip_is_visible_even_below_tolerance(self):
        self.assertEqual(diagnostic.TOLERANCE, TOLERANCE)
        cold = {6.3: (0, 0, {'phase': -0.3 - 1e-11})}
        warm = {6.3: (2 * TOLERANCE, TOLERANCE, {'phase': -0.3})}
        report = diagnostic._compare_points({(1.0, False): cold}, {(1.0, False): warm}, -0.3)
        self.assertEqual(report['si']['above_tolerance'], 0)
        self.assertEqual(report['charge_balance']['above_tolerance'], 1)
        self.assertEqual(report['ionic_strength']['above_tolerance'], 0)
        self.assertEqual(report['threshold_flips'], 1)
        self.assertEqual(report['nearest']['-0.3']['ph'], 6.3)
