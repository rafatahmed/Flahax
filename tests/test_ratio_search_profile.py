# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Check exclusive work attribution without running the expensive reserve search in CI."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from flahax import aqueous_model, ratio_analysis_uncertainty, ratio_ph_refinement, ratio_recipe
from flahax import ratio_search
from flahax.delivery_contracts import DeliveryError
from tools import ratio_search_profile as profile


def probe(*args):
    return aqueous_model._solve()


def verify():
    probe()
    ratio_ph_refinement.refine_ph(probe, [6.0], [], 0)


def plan(*, counted_mmol_l, **options):
    probe()
    if counted_mmol_l > 1:
        raise DeliveryError('ratio_infeasible', 'allocation failed')
    ratio_recipe.verify_rounded_recipe()
    ratio_analysis_uncertainty.verify_analysis_uncertainty()
    return {'uncertainty_verification': {'scenario_count': 1}}


def search(command, payload):
    for strength in (1, 2, 3, 1.5, 1):
        try:
            ratio_search.plan_ratio_recipe(counted_mmol_l=strength)
        except DeliveryError:
            pass
    return {
        'status': 'found',
        'recipe': {'rounded_verification': {'status': 'passed'}},
        'requested_strength_mmol_l': 1,
        'initial_scan_points': 3,
        'evaluation_count': 4,
        'evaluations': [
            {'strength_mmol_l': value, 'status': 'passed' if value == 1 else 'failed'}
            for value in (1, 1.5, 2, 3)
        ],
    }


class RatioProfileTests(unittest.TestCase):
    def test_reserve_report_separates_nested_work_and_keeps_failed_attempts(self):
        def grid(solve_at, base, phases, limit):
            solve_at(base[0])
            solve_at(6.01)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'profile.json'
            with (
                patch.object(aqueous_model, '_solve', return_value=SimpleNamespace(iterations=3)),
                patch.object(ratio_search, 'plan_ratio_recipe', plan),
                patch.object(ratio_recipe, 'verify_rounded_recipe', verify),
                patch.object(ratio_analysis_uncertainty, 'verify_analysis_uncertainty', verify),
                patch.object(ratio_ph_refinement, 'refine_ph', grid),
                patch('flahax.planning_cli.execute', side_effect=search) as execute,
                patch('sys.argv', ['profile', 'reserve', '--output', str(path)]),
                redirect_stdout(io.StringIO()),
            ):
                runpy.run_path(profile.__file__, run_name='__main__')
                self.assertIs(ratio_search.plan_ratio_recipe, plan)
            report = json.loads(path.read_text(encoding='utf-8'))
        source = profile.budgets.ROOT / 'examples/steiner-nutrient-reserve-search.json'
        execute.assert_called_once_with('ratio', json.loads(source.read_text(encoding='utf-8')))
        self.assertEqual(report['total'], {'solves': 17, 'newton_iterations': 51})
        self.assertEqual(report['evaluations'], 4)
        self.assertEqual(report['stages']['scan']['total']['solves'], 9)
        self.assertEqual(report['stages']['transition']['total']['solves'], 1)
        self.assertEqual(report['stages']['rebuild']['scenarios'], 1)
        self.assertEqual(report['candidates'][1]['status'], 'failed')
        self.assertEqual(report['candidates'][1]['scenarios'], 0)
        work = report['stages']['rebuild']['work']
        for name in (
            'allocation',
            'nominal',
            'scenario',
            'nominal_grid',
            'scenario_grid',
            'nominal_refinement',
            'scenario_refinement',
        ):
            self.assertEqual(work[name], {'solves': 1, 'newton_iterations': 3})

    def test_unreconciled_work_cannot_be_published(self):
        from collections import Counter

        result = {
            'status': 'found',
            'recipe': {'rounded_verification': {'status': 'passed'}},
            'requested_strength_mmol_l': 1,
            'initial_scan_points': 1,
            'evaluation_count': 1,
            'evaluations': [{'strength_mmol_l': 1, 'status': 'passed'}],
        }
        row = dict(strength=1, work={}, total=Counter(), scenarios=0)
        counts = dict(solves=1, newton_iterations=2)
        with self.assertRaisesRegex(ValueError, 'Candidate trace'):
            profile._report(result, [row], counts)
        with self.assertRaisesRegex(ValueError, 'Candidate work'):
            profile._report(result, [dict(row, total=Counter(counts)), row], counts)
        with self.assertRaisesRegex(ValueError, 'Unattributed'):
            profile._report(result, [row.copy(), row.copy()], counts)

    def test_search_error_restores_instrumentation(self):
        original = (ratio_search.plan_ratio_recipe, aqueous_model._solve)
        with patch('flahax.planning_cli.execute', side_effect=RuntimeError('interrupted')):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                profile.profile('standard')
        self.assertEqual(original, (ratio_search.plan_ratio_recipe, aqueous_model._solve))
