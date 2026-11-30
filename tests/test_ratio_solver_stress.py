# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""N3 bounded supported-domain stress through the public recipe workflow: the boundary cases.

The generated stress cases are in ``test_ratio_solver_stress_1`` to ``_5``.
"""

import unittest

from flahax import plan_ratio_recipe
from flahax.delivery_contracts import DeliveryError
from tests.ratio_allocation_cases import base_request
from tests.ratio_solver_stress_support import CHUNKS


class StressModuleTests(unittest.TestCase):
    def test_every_stress_chunk_has_its_own_module(self):
        # More cases need another module, so that no chunk grows past about two minutes.
        self.assertEqual(CHUNKS, 5)


class SolverBoundaryTests(unittest.TestCase):
    def test_nonfinite_negative_and_boolean_inputs_are_rejected(self):
        for key, value in (
            ('ph', float('nan')),
            ('counted_mmol_l', float('inf')),
            ('counted_mmol_l', -1),
            ('volume_litres', True),
            ('cation_shares', [50, -1, 20]),
            ('anion_shares', [0, 0, 0]),
        ):
            with self.subTest(field=key, value=value):
                req = base_request()
                req[key] = value
                with self.assertRaises(DeliveryError) as caught:
                    plan_ratio_recipe(**req)
                expected = (
                    'invalid_analysis_uncertainty'
                    if key == 'volume_litres'
                    else 'invalid_ratio_input'
                )
                self.assertEqual(caught.exception.code, expected)

    def test_required_assays_and_unsupported_inputs_are_rejected(self):
        for change in (
            'missing_assay',
            'missing_counterion_bound',
            'unknown_water_ion',
            'unknown_phase',
            'reactive_impurity',
        ):
            req = base_request()
            expected = None
            if change == 'missing_assay':
                req['uncertainty']['product_element_factors'].pop('Synthetic KH2PO4')
                expected = 'invalid_analysis_uncertainty'
            elif change == 'missing_counterion_bound':
                req['products'][-1]['product']['elements'].pop('Na')
                req['uncertainty']['product_element_factors']['Synthetic sodium-bearing base'].pop(
                    'Na'
                )
                expected = 'invalid_totals'
            elif change == 'unknown_water_ion':
                req['water']['totals_mol_kg']['NO2-'] = 0.001
                expected = 'invalid_ratio_water'
            elif change == 'unknown_phase':
                req['selected_phases'] = ['Invented mineral']
                expected = 'invalid_phases'
            else:
                req['uncertainty']['impurity_model'] = 'carbonate'
                expected = 'invalid_analysis_uncertainty'
            with self.subTest(change=change), self.assertRaises(DeliveryError) as caught:
                plan_ratio_recipe(**req)
            self.assertEqual(caught.exception.code, expected)

    def test_insufficient_uncertainty_budget_is_incomplete(self):
        req = base_request()
        req['uncertainty']['max_scenarios'] = 1
        result = plan_ratio_recipe(**req)
        self.assertEqual(result['nutrient_ceiling_reserve']['fraction'], 0.05)
        self.assertEqual(result['rounded_verification']['status'], 'passed')
        check = result['uncertainty_verification']
        self.assertEqual(check['status'], 'incomplete')
        self.assertIn('insufficient_sampling_budget', check['failed_checks'])
        self.assertEqual(check['scenario_count'], 0)
        self.assertFalse(result['verified'])
        self.assertFalse(result['stable'])


class RefinementBudgetTests(unittest.TestCase):
    def test_below_limit_samples_do_not_hide_exhausted_refinement(self):
        import math
        from types import SimpleNamespace
        from flahax.ratio_ph_refinement import refine_ph

        phases = ('CaHPO4:2H2O', 'CaHPO4', 'Hydroxylapatite')
        grid = [6.28 + i * 0.001 for i in range(41)]

        def curve(ph):
            # Deliberately oscillatory numerical fixture, not a chemical
            # prediction.
            value = -1 + 0.01 * math.cos(1000 * math.pi * (ph - 6.28))
            return SimpleNamespace(saturation_indices=dict.fromkeys(phases, value))

        states, report = refine_ph(curve, grid, phases, -0.3000001)
        self.assertTrue(
            all(s.saturation_indices[p] < -0.3000001 for s in states.values() for p in phases)
        )
        self.assertFalse(report['complete'])
        self.assertTrue(report['unresolved_intervals'])
        self.assertLessEqual(report['added_points'], report['max_additional_points'])
        self.assertLessEqual(report['rounds'], report['max_rounds'])
        self.assertFalse(report['continuous_extrema_proved'])


class RoundedBoundaryTests(unittest.TestCase):
    def test_coarse_rounding_cannot_inherit_the_unrounded_pass(self):
        req = base_request(1.2680127620697021)
        req['mass_decimals'] = 0
        result = plan_ratio_recipe(**req)
        self.assertTrue(result['limit_assessment']['passed'])
        self.assertEqual(result['rounded_verification']['status'], 'failed')
        self.assertNotEqual(result['uncertainty_verification']['status'], 'passed')
        self.assertFalse(result['verified'])
        self.assertFalse(result['stable'])

    def test_adjacent_rounded_candidates_respect_nitrate_reserve(self):
        reserve_boundary()


def reserve_boundary():
    results = []
    for strength, expected in (
        (1.2680127620697021, 'passed'),
        (1.268019676208496, 'failed'),
    ):
        result = plan_ratio_recipe(**base_request(strength))
        rounded, check = result['rounded_verification'], result['uncertainty_verification']
        assert result['nutrient_ceiling_reserve']['fraction'] == 0.05
        assert rounded['status'] == 'passed'
        assert check['status'] == expected
        assert check['scenario_count'] == 128
        assert all(x['complete'] for x in check['ph_refinement']['scenarios'])
        assert all(x['si'] < -0.3000001 for x in check['phase_maxima'].values())
        assert check['worst_ratio_relative_error'] <= 0.01
        assert check['worst_concentration_relative_error'] <= 0.02
        if expected == 'failed':
            assert check['failed_checks'] == ['nutrient_limits']
            assert check['elemental_mg_l_ranges']['N_NO3'][1] > 5.7
        else:
            assert check['elemental_mg_l_ranges']['N_NO3'][1] <= 5.7
        assert not result['verified'] and not result['stable']
        results.append(result)
    return results
