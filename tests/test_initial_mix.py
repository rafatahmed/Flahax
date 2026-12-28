# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Reuse only a matching unadjusted pH within one workflow."""

import unittest
from unittest.mock import patch

from flahax import VolumeLitres, load_library
from flahax import fertilizer_workflow as workflow
from flahax.measured_water import nutrient_mg_per_litre
from tests.test_ph_adjustment import RO


def _plan(config):
    return workflow.plan_fertilizer_workflow(
        [p for p in load_library()['salts'] if p['formula'] == 'KNO3'],
        {'K': 10},
        nutrient_mg_per_litre(config['water_totals'], 1000, 1000),
        [4, 9],
        final_volume=VolumeLitres(1000),
        equilibrium=config,
        ph_adjustment=dict(products=[], maximum_reagent_volume_litres=1),
    )


class InitialMixTests(unittest.TestCase):
    def test_one_mixed_solve_per_request_including_measured_charge(self):
        measured = dict(
            RO, water_totals={'Na+': 0.001, 'Cl-': 0.00095, 'CO3-2': 0}, measured_ph=7.8
        )
        for config in (RO, measured, RO):
            with (
                self.subTest(config=config),
                patch.object(
                    workflow, 'calculate_equilibrium_ph', wraps=workflow.calculate_equilibrium_ph
                ) as solve,
            ):
                stages = _plan(config).stages
                chemistry = stages['chemistry'].value
                mixed = chemistry['mixed']
                initial = stages['ph_adjustment'].value.unadjusted_state
                self.assertEqual(mixed, initial)
                self.assertIsNot(mixed.totals, initial.totals)
                self.assertEqual(sum('K+' in call.args[0] for call in solve.call_args_list), 1)
                self.assertAlmostEqual(
                    initial.charge_balance, chemistry['residual_charge_eq'], places=10
                )
                self.assertEqual(chemistry['residual_charge_eq'] != 0, config is measured)

    def test_later_mix_is_independent_even_for_same_recipe(self):
        planner = workflow.plan_coupled_ph

        def replay(*args, **options):
            plan = planner(*args, **options)
            self.assertEqual(options['mix'](plan.unadjusted_recommendation), plan.unadjusted_state)
            return plan

        with (
            patch.object(workflow, 'plan_coupled_ph', replay),
            patch.object(
                workflow, 'calculate_equilibrium_ph', wraps=workflow.calculate_equilibrium_ph
            ) as solve,
        ):
            self.assertEqual(_plan(RO).stages['ph_adjustment'].status, 'calculated')
        self.assertEqual(solve.call_count, 3)  # Water, mixed, replay.

    def test_rebuilt_composition_must_match_exactly(self):
        dose_totals = workflow._dose_totals
        calls = 0

        def changed(*args):
            nonlocal calls
            totals = dose_totals(*args)
            calls += 1
            if calls == 2:
                totals['K+'] += 1e-12
            return totals

        with patch.object(workflow, '_dose_totals', changed):
            stages = _plan(RO).stages
        self.assertNotEqual(
            stages['chemistry'].value['mixed'].totals,
            stages['ph_adjustment'].value.unadjusted_state.totals,
        )

    def test_mix_snapshot_preserves_charge_and_phase_selection(self):
        totals = {'Na+': 0.001}
        conditions = dict(temperature_c=25, residual_charge=0, phases=[], carbon_boundary='closed')
        initial = workflow._mix_inputs(totals, **conditions)
        self.assertNotEqual(
            initial, workflow._mix_inputs(totals, **dict(conditions, residual_charge=1e-12))
        )
        conditions['phases'].append('Calcite')
        self.assertNotEqual(initial, workflow._mix_inputs(totals, **conditions))

    def test_changed_conditions_still_run_solver_validation(self):
        arguments = workflow._ph_arguments
        for change, error in (
            (dict(temperature_c=26), 'temperature_out_of_range'),
            (dict(carbon_boundary='open'), 'unsupported_carbon_boundary'),
            (dict(phases=['unknown']), 'unknown_phase'),
        ):
            with (
                self.subTest(change=change),
                patch.object(
                    workflow, '_ph_arguments', side_effect=[arguments(RO), arguments(RO) | change]
                ),
            ):
                stages = _plan(RO).stages
                self.assertEqual(stages['chemistry'].status, 'calculated')
                self.assertEqual(stages['ph_adjustment'].error_code, error)
