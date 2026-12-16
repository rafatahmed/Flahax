# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower journey: reagent qualification, direction and the joint pH fit."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flahax.engine import load_library
from flahax.result_wording import target_attainment
from tests.grower_journey_support import NITRIC_65, tomato


class ReagentQualificationTests(unittest.TestCase):
    def test_only_declared_solvent_and_mass_caps_enter_the_joint_configuration(self):
        from flahax.batch_request import joint_configuration, acid_record
        from flahax.ph_adjustment import catalogue_ph_reagents
        from flahax.delivery_contracts import DeliveryError

        unqualified = acid_record('HNO3:0.6:1.37')
        declared = acid_record('HNO3:0.65:1.39:aqueous:0.35')
        dry = next(r for r in catalogue_ph_reagents() if r['chemicalFormula'] == 'KHCO3')
        config = joint_configuration([], [dry, declared, unqualified], 100, 2, solid_cap=12)
        self.assertNotIn(unqualified['id'], config['reagent_solvent_fractions'])
        self.assertEqual(config['reagent_solvent_fractions'][declared['id']], 0.35)
        self.assertEqual(config['maximum_reagent_mass_g'][dry['id']], 12)
        self.assertNotIn(dry['id'], config['sequential_fallbacks'])
        for solvent in ('abc', 'nan', '-0.1', '0.9'):
            with self.assertRaises(DeliveryError):
                acid_record('HNO3:0.60:1.37:acid:' + solvent)
        for cap in (-1, True, float('nan')):
            with self.assertRaises(DeliveryError):
                joint_configuration([], [dry], 100, 2, solid_cap=cap)

    def test_undeclared_physical_form_cannot_bypass_a_liquid_volume_cap(self):
        from flahax.batch_request import joint_configuration

        reagent = dict(id='unknown', chemicalFormula='KHCO3', massFraction=0.95)
        config = joint_configuration([], [reagent], 100, 2)
        self.assertNotIn('unknown', config['sequential_fallbacks'])
        self.assertNotIn('unknown', config['maximum_reagent_mass_g'])

    def test_sequential_solid_still_honours_a_declared_mass_cap(self):
        from flahax import catalogue_ph_reagents, plan_fertilizer_workflow, VolumeLitres
        from flahax.batch_request import joint_configuration
        from tests.test_joint_workflow import RO

        pool = [next(p for p in load_library()['salts'] if p['name'] == 'Potassium Nitrate')]
        solid = next(p for p in catalogue_ph_reagents() if p['chemicalFormula'] == 'KHCO3')
        solid = dict(solid, solventMassFraction=None)
        for cap in (1, 100):
            joint = joint_configuration(pool, [solid], 1000, 5, cap)
            stage = plan_fertilizer_workflow(
                pool,
                {'K': 100},
                {},
                8,
                final_volume=VolumeLitres(1000),
                equilibrium=RO,
                ph_adjustment=dict(
                    products=[solid],
                    joint=joint,
                    correct_mixed_ph=True,
                    maximum_reagent_volume_litres=5,
                ),
            ).stages['ph_adjustment']
            if cap == 1:
                self.assertIsNone(stage.value.selected)
                self.assertEqual(stage.value.candidates[0].error_code, 'dose_limit_exceeded')
            else:
                self.assertEqual(stage.value.selected.joint_result['status'], 'sequential')
                self.assertTrue(1 < stage.value.selected.reagent_mass_g < cap)

    def test_joint_dry_candidate_obeys_its_mass_cap_without_a_density(self):
        from flahax import catalogue_ph_reagents, plan_fertilizer_workflow, VolumeLitres
        from flahax.batch_request import joint_configuration
        from tests.test_joint_workflow import RO

        pool = [next(p for p in load_library()['salts'] if p['name'] == 'Potassium Nitrate')]
        solid = next(p for p in catalogue_ph_reagents() if p['chemicalFormula'] == 'KHCO3')
        for cap in (1000, 0):
            joint = joint_configuration(pool, [solid], 1000, 5, cap)
            adjustment = dict(
                products=[solid],
                joint=joint,
                correct_mixed_ph=True,
                maximum_reagent_volume_litres=5,
            )
            stage = plan_fertilizer_workflow(
                pool,
                {'K': 100},
                {},
                8,
                final_volume=VolumeLitres(1000),
                equilibrium=RO,
                ph_adjustment=adjustment,
            ).stages['ph_adjustment']
            if cap == 0:
                self.assertIsNone(stage.value.selected)
            else:
                candidate = stage.value.selected
                self.assertEqual(candidate.joint_result['reason'], 'residual_criteria_met')
                self.assertTrue(0 < candidate.reagent_mass_g <= cap)
                self.assertIsNone(candidate.reagent_volume_litres)
                self.assertAlmostEqual(candidate.target.ph, 8, places=4)

    def test_known_density_does_not_change_the_display_unit_of_a_dry_product(self):
        from flahax import (
            catalogue_ph_reagents,
            plan_fertilizer_workflow,
            summarize_batch,
            VolumeLitres,
        )
        from flahax.batch_request import joint_configuration
        from tests.test_joint_workflow import RO

        pool = [next(p for p in load_library()['salts'] if p['name'] == 'Potassium Nitrate')]
        solid = next(p for p in catalogue_ph_reagents() if p['chemicalFormula'] == 'KHCO3')
        # Synthetic density to distinguish a computable volume from the
        # unit used to weigh a solid.
        solid = dict(solid, densityKgPerL=1.2)
        config = joint_configuration(pool, [solid], 1000, 5, 100)
        flow = plan_fertilizer_workflow(
            pool,
            {'K': 100},
            {},
            8,
            final_volume=VolumeLitres(1000),
            equilibrium=RO,
            ph_adjustment=dict(
                products=[solid],
                joint=config,
                correct_mixed_ph=True,
                maximum_reagent_volume_litres=5,
            ),
        )
        summary = summarize_batch(flow, pool, title='Mass-unit fixture', water_label='RO')
        selected = summary['ph']['selected']
        self.assertGreater(selected['mass_g_per_batch'], 0)
        self.assertIsNone(selected['volume_ml_per_batch'])

    def test_measured_water_reference_reaches_the_target_in_an_explicit_joint_fit(self):
        from tests.catalogue_history import historical_catalogue
        from tests.test_grower_sheet import WELL

        with historical_catalogue(), tempfile.TemporaryDirectory() as folder:
            well = Path(folder) / 'well.json'
            well.write_text(json.dumps(WELL), encoding='utf-8')
            summary = tomato(
                water=str(well),
                water_share=8,
                acid=['HNO3:0.60:1.37:aqueous:0.40'],
                limit=[('Na', 68.97), ('Cl', 106.35), ('N_NH4', 14)],
            )
        chosen = summary['ph']['selected']
        self.assertIsNotNone(chosen, summary['ph']['message'])
        self.assertIn(
            chosen['joint']['status'],
            ('numerical_candidate', 'stationary_point', 'bounded_best_fit'),
        )
        self.assertAlmostEqual(chosen['joint']['finalPh'], 5.8, places=4)
        # Every target met and the pH planned: nothing is left to judge (the status matrix).
        self.assertEqual(summary['status'], 'ready')

    def test_dry_reagent_uses_mass_without_a_declared_joint_mass_cap(self):
        from flahax import catalogue_ph_reagents

        solid = next(p for p in catalogue_ph_reagents() if p['chemicalFormula'] == 'KHCO3')
        with tempfile.TemporaryDirectory() as folder:
            reagents = Path(folder) / 'reagents.json'
            reagents.write_text(json.dumps([solid]), encoding='utf-8')
            summary = tomato(
                formula='Lettuce 2 (Howard Resh)', ph=6.5, reagents=str(reagents), acid=[]
            )
        chosen = summary['ph']['selected']
        self.assertIsNotNone(chosen, summary['ph']['message'])
        self.assertEqual(chosen['product_id'], solid['id'])
        self.assertEqual(chosen['joint']['status'], 'sequential')
        self.assertIsNone(chosen['volume_ml_per_batch'])
        self.assertGreater(chosen['mass_g_per_batch'], 0)
        self.assertIn('mass cap', chosen['joint']['reason'])
        self.assertAlmostEqual(summary['chemistry']['final_ph'], 6.5, places=4)


class DirectionTests(unittest.TestCase):
    def test_missing_base_is_reported_without_trying_the_offered_acid(self):
        with (
            patch('flahax.batch_request.catalogue_ph_reagents', return_value=[]),
            patch('flahax.joint_workflow.solve_joint_problem') as solver,
        ):
            ph = tomato()['ph']
        solver.assert_not_called()
        self.assertIsNone(ph['selected'])
        self.assertIn('none was offered: add a base', ph['message'])

    def test_only_reagents_in_the_needed_direction_enter_the_joint_solver(self):
        from flahax.delivery_contracts import DeliveryError

        def record(problem, *args, **kwargs):
            calls.append(problem.reagent.product_id)
            raise DeliveryError('joint_search_incomplete', 'direction probe')

        for target, direction in ((5.8, 'base'), (4.5, 'acid'), (4.8927367, 'none')):
            with self.subTest(target=target):
                calls = []
                with patch('flahax.joint_workflow.solve_joint_problem', side_effect=record):
                    ph = tomato(ph=target, acid=[NITRIC_65 + ':0.35'])['ph']
                self.assertEqual(ph['direction'], direction)
                expected = {
                    c['product_id'] for c in ph['candidates'] if c['direction'] == direction
                }
                self.assertTrue(set(calls) <= expected, calls)
                if direction == 'base':
                    self.assertIn('cmz1kohsol45q8z9phup00001', calls)
                    self.assertIn('HNO3-0.65-1.39', {c['product_id'] for c in ph['skipped']})
                elif direction == 'acid':
                    self.assertIn('HNO3-0.65-1.39', calls)
                self.assertEqual(bool(calls), direction != 'none')


class JointFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = tomato()

    def test_every_evaluated_reagent_carries_its_joint_fit_record(self):
        candidates = self.summary['ph']['candidates']
        self.assertTrue(candidates)
        for candidate in candidates:
            self.assertIn('joint', candidate, candidate['product'])
            self.assertTrue(candidate['joint']['status'], candidate['product'])

    def test_tomato_converges_with_verified_ph_charge_and_reported_misses(self):
        from flahax.report_html import render_report, render_batch_sheet
        from flahax.requirement_fit import PH_TOLERANCE

        ph = self.summary['ph']
        self.assertEqual(ph['selected']['formula'], 'KOH')
        result = ph['selected']['joint']
        self.assertEqual(result['reason'], 'first_order_stationarity')
        self.assertLessEqual(result['stationarityResidual'], 1e-6)
        self.assertLessEqual(abs(result['finalPh'] - ph['target_ph']), PH_TOLERANCE)
        self.assertLessEqual(abs(result['chargeResidual']), result['chargeTolerance'])
        formulation = self.summary['formulation']
        self.assertEqual(self.summary['statuses']['numerical'], 'stationary_point')
        self.assertFalse(formulation['targets_met'])
        self.assertEqual(self.summary['status'], 'requires_review')
        phosphorus = next(row for row in formulation['rows'] if row['symbol'] == 'P')
        self.assertEqual(phosphorus['target'], 50)
        self.assertAlmostEqual(phosphorus['final'], 50.125, places=2)
        # #519: the sentence counts misses outside the acceptable range, as the card does.
        missed, inside = target_attainment(self.summary)
        verdict = (
            f'no, {missed} outside the acceptable range'
            if missed
            else f'yes, {inside} inside the acceptable range'
        )
        for render in (render_report, render_batch_sheet):
            self.assertIn(f'Nutrient targets met: {verdict}', render(self.summary))

    def test_the_selected_reagent_fit_never_claims_acceptance_or_global_optimality(self):
        joint = self.summary['ph']['selected']['joint']
        self.assertIs(joint['accepted'], False)
        self.assertIs(joint['globalOptimalityProven'], False)
        self.assertIn('chargeResidual', joint)


if __name__ == '__main__':
    unittest.main()
