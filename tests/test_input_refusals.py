# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Input refusals that no other test asserted (#499). Each case names the
refusal code or message, so another failure cannot stand in for it.
"""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from flahax import DeliveryError, JointProblem, load_library, plan_acid_options
from flahax.batch_request import _target_ph, left_out_products
from flahax.batch_volumetric_stocks import _measure_bounds
from flahax.calculated_ph import calculate_equilibrium_ph
from flahax.composition import _split_terms
from flahax.delivery_plan import compose_delivery_plan
from flahax.deviation_ranges import normalize_ranges
from flahax.equilibrium import solve_calcite_co2_equilibrium
from flahax.injector_sizing import size_injection_requirements
from flahax.joint_solver import solve_joint_problem
from flahax.lab_workbook import WorkbookImportError, _Book
from flahax.measured_water import balance_water_analysis
from flahax.mix_store import Store
from flahax.phosphate_complexes import calcium_magnesium_phosphate_speciation
from flahax.planning_cli import execute
from flahax.ratio_search import search_ratio_recipe
from flahax.root_finding import shrink_bracket
from flahax.stock_solubility import _points
from flahax.stock_volumes import CONTAINERS, prepare_stocks
from flahax.struvite_mixture import (
    solve_charge_balanced_struvite_mixture,
    struvite_mixture_speciation,
)
from flahax.trace_equilibrium import ChMicroProductDose, solve_ch_micro_equilibrium
from tests.test_joint_fit import controls, problem
from tests import test_joint_workflow, test_water_workflow


class RefusalCase(unittest.TestCase):
    def refused(self, code, message, call, *args, **kwargs):
        with self.assertRaises(DeliveryError) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertIn(message, str(caught.exception))


class ChemistryRefusalTests(RefusalCase):
    def test_acid_selection_refuses_a_ph_outside_0_to_14(self):
        arguments = test_water_workflow.AcidSelectionTests().arguments()
        for change in (dict(initial_ph=20), dict(target_ph=-1)):
            with self.subTest(change=change):
                self.refused(
                    'out_of_range',
                    'pH must be finite in [0,14]',
                    plan_acid_options,
                    **(arguments | change),
                )

    def test_acid_selection_rejects_a_target_above_the_starting_ph(self):
        arguments = test_water_workflow.AcidSelectionTests().arguments()
        planned = plan_acid_options(**(arguments | dict(initial_ph=5.0, target_ph=6.5)))
        self.assertIsNone(planned.selected_product_id)
        candidate = planned.candidates[0]
        self.assertEqual(candidate.error_code, 'wrong_reagent_direction')
        self.assertIn('cannot satisfy a base requirement', candidate.message)

    def test_calculated_ph_needs_25_degrees(self):
        self.refused(
            'temperature_out_of_range',
            '25 C reaction set',
            calculate_equilibrium_ph,
            {},
            phases=[],
            temperature_c=20,
        )

    def test_calculated_ph_refuses_a_negative_total(self):
        self.refused(
            'invalid_totals',
            'finite nonnegative',
            calculate_equilibrium_ph,
            {'Na+': -0.001},
            phases=[],
        )

    def test_calcite_equilibrium_refuses_a_nonfinite_pco2(self):
        self.refused(
            'invalid_value',
            'log_pco2 must be finite',
            solve_calcite_co2_equilibrium,
            float('nan'),
        )

    def test_water_balance_refuses_an_unknown_component(self):
        self.refused(
            'invalid_totals',
            'unknown analytical component Unobtainium',
            balance_water_analysis,
            {'Unobtainium': 0.001},
            measured_ph=7,
            alkalinity_eq_per_kg=None,
            phases=[],
            temperature_c=25,
            analysis_id='w',
            below_detection=(),
        )

    def test_phosphate_complexes_refuse_a_nonfinite_input(self):
        self.refused(
            'invalid_value',
            'complexation inputs must be finite',
            calcium_magnesium_phosphate_speciation,
            0.001,
            0.001,
            0.001,
            0.001,
            float('nan'),
            0.01,
        )

    def test_struvite_mixture_refuses_a_zero_total(self):
        self.refused(
            'out_of_range',
            'invalid fixed-pH struvite mixture inputs',
            struvite_mixture_speciation,
            0.0,
            0.001,
            0.001,
            0.001,
            7,
            0.01,
        )

    def test_struvite_balance_refuses_a_negative_counter_ion(self):
        self.refused(
            'out_of_range',
            'counter-ion',
            solve_charge_balanced_struvite_mixture,
            0.001,
            0.001,
            0.001,
            0.001,
            -0.0001,
        )

    def test_trace_equilibrium_refuses_ph_and_ionic_strength_outside_its_domain(self):
        totals = ChMicroProductDose(0.01).totals()
        self.refused(
            'out_of_range',
            'pH must be finite and in [0, 14]',
            solve_ch_micro_equilibrium,
            totals,
            20.0,
            0.05,
        )
        self.refused(
            'activity_model_out_of_range',
            'trace model requires',
            solve_ch_micro_equilibrium,
            totals,
            6.0,
            2.0,
        )

    def test_a_formula_with_an_open_bracket_is_unbalanced(self):
        with self.assertRaisesRegex(ValueError, 'unbalanced formula'):
            _split_terms('Ca(NO3')


class RequestRefusalTests(RefusalCase):
    def test_confirmed_products_must_be_a_list_of_ids(self):
        self.refused(
            'invalid_remedy',
            'must be a list of catalogue IDs',
            left_out_products,
            load_library(),
            [],
            'abc',
        )

    def test_a_ph_interval_needs_both_ends(self):
        for low, high in ((5.5, None), (None, 6.5)):
            with self.subTest(low=low, high=high):
                options = SimpleNamespace(ph=6.0, ph_min=low, ph_max=high)
                self.refused('invalid_value', 'needs both ph_min and ph_max', _target_ph, options)

    def test_a_dose_below_its_measuring_error_is_infeasible(self):
        self.refused(
            'rounded_dose_infeasible', 'smaller than its declared error', _measure_bounds, 1, 2
        )

    def test_a_delivery_plan_needs_an_audit_record(self):
        from tests.test_delivery_plan import DeliveryPlanTests

        plan = DeliveryPlanTests().make_plan()
        self.refused(
            'missing_field',
            'audit_record is required',
            compose_delivery_plan,
            plan.recipe,
            plan.stocks,
            None,
            plan.commands,
            {},
        )

    def test_deviation_ranges_must_be_a_mapping(self):
        self.refused('invalid_type', 'must be a mapping', normalize_ranges, ['percent'])

    def test_injector_sizing_needs_a_volume_or_an_area_and_depth(self):
        for volumes in ({}, dict(final_volume_litres=100, active_area_m2=10, gross_depth_mm=1)):
            with self.subTest(volumes=volumes):
                self.refused(
                    'ambiguous_volume',
                    'batch volume OR active area',
                    size_injection_requirements,
                    duration_hours=1,
                    channels=[],
                    equipment_type='venturi',
                    **volumes,
                )

    def test_a_missing_saved_item_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.refused('unknown_item', 'no saved water named', Store(tmp).load, 'waters', 'none')

    def test_a_file_that_is_not_a_workbook_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'broken.xlsx'
            path.write_bytes(b'not a zip archive')
            with self.assertRaisesRegex(WorkbookImportError, 'Invalid XLSX structure'):
                _Book(path)

    def test_planning_input_must_be_an_object(self):
        self.refused('invalid_type', 'expected a JSON object', execute, 'workflow', [])

    def test_a_fixed_strength_and_a_range_cannot_be_combined(self):
        self.refused(
            'duplicate_strength',
            'fixed strength or strength_range',
            execute,
            'ratio',
            {'strength_range': [20, 30], 'counted_mmol_l': 25},
        )

    def test_a_strength_search_needs_a_ph_range(self):
        self.refused(
            'missing_ph_range',
            'A strength search requires ph_range',
            search_ratio_recipe,
            strength_range=[20, 30],
        )

    def test_solubility_points_must_be_a_sequence(self):
        self.refused('invalid_solubility_table', 'points must be a sequence', _points, 5)

    def test_stock_mode_must_be_known(self):
        tanks = {name: 100 for name in CONTAINERS}
        self.refused(
            'invalid_value',
            'mode must be one of',
            prepare_stocks,
            tank_litres=tanks,
            ratio=100,
            mode='banana',
            irrigation_litres=5000,
        )

    def test_one_irrigation_mode_needs_the_irrigation_volume(self):
        tanks = {name: 100 for name in CONTAINERS}
        self.refused(
            'invalid_value',
            'needs irrigation_litres',
            prepare_stocks,
            tank_litres=tanks,
            ratio=100,
            mode='once',
        )


class SolverRefusalTests(RefusalCase):
    def test_a_root_bracket_must_be_finite(self):
        with self.assertRaisesRegex(ValueError, 'must be finite'):
            shrink_bracket(lambda x: x, -1.0, -1.0, 1.0, 1.0, width=float('inf'), max_steps=100)

    def test_a_root_bracket_needs_opposite_signs(self):
        with self.assertRaisesRegex(ValueError, 'opposite signs'):
            shrink_bracket(lambda x: x * x + 1, 0.0, 1.0, 1.0, 2.0, width=1e-6, max_steps=100)

    def test_curvature_block_must_be_boolean(self):
        p = problem()
        self.refused(
            'invalid_value',
            'curvature_block must be boolean',
            solve_joint_problem,
            p,
            {},
            0,
            **controls(p, curvature_block='yes'),
        )

    def test_stationarity_and_active_bound_controls_come_together(self):
        p = problem()
        self.refused(
            'invalid_value',
            'must be supplied together',
            solve_joint_problem,
            p,
            {},
            0,
            **controls(p, stationarity_tolerance=1e-6),
        )

    def test_a_nonfinite_scaled_residual_rejects_the_trial(self):
        p = problem()
        evaluate = JointProblem.evaluate

        def unbounded(self, doses, reagent):
            return evaluate(self, doses, reagent) | {'chargeResidual': float('inf')}

        with patch.object(JointProblem, 'evaluate', unbounded):
            result = solve_joint_problem(p, {}, 0, **controls(p))
        self.assertEqual(result['diagnostics']['lastError'], 'numerical_failure')
        self.assertFalse(result['accepted'])

    def test_joint_controls_must_be_a_mapping(self):
        for value in (5, {test_joint_workflow.ACIDS[0]['id']: 5}):
            with self.subTest(controls=value):
                stage = test_joint_workflow.JointWorkflowTests().positive_case({'controls': value})
                candidate = stage.value.candidates[0]
                self.assertIsNone(stage.value.selected)
                self.assertEqual(candidate.error_code, 'invalid_type')


if __name__ == '__main__':
    unittest.main()
