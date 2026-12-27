# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Selective cold rechecks, recovery and isolation (#596)."""

from contextlib import redirect_stdout
from io import StringIO
import json
import runpy
import unittest
from unittest.mock import patch

from flahax import aqueous_model as model, ratio_search, ratio_verification as verification
from tests.test_reserve_setup_profile import small_search
from tests.test_nominal_drift import small_inputs
from tests.test_ph_warm_start import TOTALS
from tools import nominal_recheck as trial


class RecheckTests(unittest.TestCase):
    def test_both_thresholds_rechecked_before_refinement(self):
        limit = -0.3 - verification.SI_GUARD
        phase = trial.drift.PHASE
        for centre in (5.4731067673, 5.4294727199):
            grid = [centre - 1e-4, centre, centre + 1e-4]

            def solve(ph):
                return verification.solve(TOTALS, ph)

            refine = trial.ratio_ph_refinement.refine_ph
            expected = refine(solve, grid, [phase], limit)
            with patch.object(verification, 'solve', wraps=model.solve) as calls:
                actual = trial._grid(refine, solve, grid, [phase], limit)
            self.assertEqual(actual, expected)
            self.assertGreater(len(actual[0]), len(grid))
            self.assertEqual(
                [c.args[1] for c in calls.call_args_list[:4]], [grid[0], centre, centre, grid[2]]
            )
            seeded = [c.args[1] for c in calls.call_args_list if c.kwargs.get('start') is not None]
            self.assertEqual(seeded, [centre])

    def test_changed_totals_abort_and_restore_solver(self):
        original = verification.solve

        def solve(ph):
            return verification.solve(TOTALS if ph == 6 else {}, ph)

        with self.assertRaisesRegex(ValueError, 'Different nominal totals'):
            trial._grid(trial.ratio_ph_refinement.refine_ph, solve, [6, 6.001], [], -0.3)
        self.assertIs(verification.solve, original)

    def test_failed_seeds_recover_cold_search(self):
        original = model._solve

        def fail(*args, **kwargs):
            if kwargs.get('start') is not None:
                raise model.DeliveryError('nonconvergent', 'forced warm failure')
            return original(*args, **kwargs)

        with patch.object(model, '_solve', fail):
            report = trial.compare(small_inputs()[trial.nominal.budgets.RATIO_SEARCH])
        work = report['trial_work']
        self.assertGreater(work['seeded'], 0)
        self.assertEqual(work['seeded'], work['fallbacks'])
        self.assertEqual(work['solves'], report['cold_work']['solves'] + work['fallbacks'])
        self.assertEqual(report['points']['si']['max_abs'], 0)
        self.assertEqual(report['propagated_fields'], [])

    def test_product_reserve_search_bypasses_experiment(self):
        payload = small_search()
        cold = ratio_search.search_ratio_recipe(**payload)
        self.assertEqual(cold['status'], 'found')
        with trial.experiment(), patch.object(trial, '_grid', side_effect=AssertionError):
            self.assertEqual(ratio_search.search_ratio_recipe(**payload), cold)

    def test_report_separates_grid_drift_from_delivery(self):
        out = StringIO()
        with (
            patch.object(trial.nominal.budgets, '_search_inputs', return_value=small_inputs()),
            redirect_stdout(out),
        ):
            runpy.run_path(trial.__file__, run_name='__main__')
        reports = json.loads(out.getvalue())
        for row in reports.values():
            self.assertEqual(row['points']['paired_points'], row['cold_work']['points'])
            self.assertGreater(row['trial_work']['seeded'], 0)
            self.assertLess(
                row['trial_work']['newton_iterations'], row['cold_work']['newton_iterations']
            )
            self.assertTrue(row['same_rebuild'])
            self.assertTrue(row['same_evaluations'])
            self.assertEqual(row['points']['threshold_flips'], 0)
        self.assertGreater(reports['wide']['points']['si']['above_tolerance'], 0)
