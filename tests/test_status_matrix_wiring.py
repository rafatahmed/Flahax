# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The batch summary reports the status matrix and the recipe verdict comes from it."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from flahax.batch_request import BatchOptions, run_batch
from flahax.batch_summary import assumed_note
from flahax.delivery_contracts import DeliveryError

ACID = ['HNO3:0.65:1.3']
WELL = dict(
    id='station-104',
    measured_ph=7.8,
    mg_per_litre=dict(
        Ca=244, Mg=100.8, K=44.2, Na=680, Cl=1280.4, S=241.43, N_NO3=3.474, HCO3=196.9
    ),
)


def batch(**options):
    base = dict(water='ro', formula='Tomato (Howard Resh)', acid=ACID, ratio=100)
    base.update(options)
    return run_batch(BatchOptions(**base))


def codes(summary, cell):
    cells = summary['matrix']['cells']
    found = cells[cell] if cell in cells else summary['matrix'][cell]
    return [f['code'] for f in found['findings']]


class RecipeVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = batch()
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)

    def exact_targets(self):
        """The recipe's own achieved nutrients as targets: every target is met by construction."""
        achieved = {
            r['symbol']: r['final'] for r in self.base['formulation']['rows'] if r['target']
        }
        path = Path(self.folder.name) / 'exact.json'
        path.write_text(json.dumps(achieved), encoding='utf-8')
        return str(path)

    def test_status_is_the_recipe_verdict(self):
        self.assertEqual(self.base['status'], self.base['matrix']['recipe'])

    def test_a_recipe_meeting_every_target_and_every_maximum_is_ready(self):
        # Targets met by construction; the incidental NH4 and Na the products carry are
        # given declared maxima, so nothing is left for a grower to judge.
        summary = batch(
            formula=None, targets=self.exact_targets(), limit=[('N_NH4', 50), ('Na', 50)]
        )
        self.assertEqual(
            [f['code'] for c in summary['matrix']['cells'].values() for f in c['findings']], []
        )
        self.assertEqual(summary['status'], 'ready')
        self.assertEqual(summary['matrix']['recipe'], 'ready')

    def test_an_incidental_nutrient_without_a_maximum_still_means_review(self):
        summary = batch(formula=None, targets=self.exact_targets())
        self.assertIn('incidental_no_maximum', codes(summary, 'target_fit'))
        self.assertEqual(summary['status'], 'requires_review')

    def test_more_tanks_needed_than_declared_keeps_the_recipe_unblocked(self):
        summary = batch(available_tanks=1)
        self.assertEqual(summary['tanks']['required_tanks'], 2)
        self.assertNotEqual(summary['status'], 'blocked')
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')
        self.assertIn('too_many_tanks', codes(summary, 'preparation'))

    def test_stock_over_capacity_is_a_preparation_finding_only(self):
        summary = batch(available_tanks=2, tank_capacities=[0.5, 0.5])
        self.assertNotEqual(summary['status'], 'blocked')
        self.assertIn('stock_over_capacity', codes(summary, 'preparation'))
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')

    def test_declared_maximum_exceeded_blocks_the_recipe(self):
        well = Path(self.folder.name) / 'well.json'
        well.write_text(json.dumps(WELL), encoding='utf-8')
        summary = batch(water=str(well), limit=[('Na', 10)])
        self.assertEqual(summary['status'], 'blocked')
        self.assertIn('declared_maximum_exceeded', codes(summary, 'target_fit'))
        self.assertEqual(summary['matrix']['cells']['target_fit']['state'], 'blocked')

    def test_precipitation_risk_makes_chemical_stability_review(self):
        summary = batch(ph=7.0)
        risk = summary['chemistry']['phase_assessment']['risk']
        self.assertTrue(risk)
        self.assertIn('precipitation_risk', codes(summary, 'chemical_stability'))
        self.assertEqual(
            summary['matrix']['cells']['chemical_stability']['state'], 'requires_review'
        )

    def test_no_precipitation_risk_leaves_chemical_stability_ready(self):
        self.assertFalse(self.base['chemistry']['phase_assessment']['risk'])
        self.assertEqual(self.base['matrix']['cells']['chemical_stability']['state'], 'ready')

    def test_ionic_strength_above_the_model_range_is_model_basis_review(self):
        targets = {
            r['symbol']: r['target'] * 5 for r in self.base['formulation']['rows'] if r['target']
        }
        path = Path(self.folder.name) / 'strong.json'
        path.write_text(json.dumps(targets), encoding='utf-8')
        summary = batch(formula=None, targets=str(path))
        self.assertIn('activity_model_out_of_range', codes(summary, 'model_basis'))
        self.assertEqual(summary['matrix']['cells']['model_basis']['state'], 'requires_review')

    def test_pH_solver_failure_does_not_block_the_recipe(self):
        failure = DeliveryError('joint_search_incomplete', 'the search did not finish')
        with mock.patch('flahax.fertilizer_workflow.plan_coupled_ph', side_effect=failure):
            summary = batch()
        self.assertNotEqual(summary['status'], 'blocked')
        self.assertIn('ph_plan_unverified', codes(summary, 'model_basis'))
        self.assertEqual(summary['matrix']['cells']['model_basis']['state'], 'requires_review')

    def test_a_summary_without_a_matrix_still_renders_its_status(self):
        legacy = dict(self.base)
        legacy.pop('matrix')
        self.assertEqual(legacy['status'], self.base['status'])


class AssumedTankNoteTests(unittest.TestCase):
    def test_an_assumed_tank_count_is_named_as_assumed(self):
        note = assumed_note('The recipe needs 3 nutrient tanks, 2 are available.', declared=False)
        self.assertIn('assumed', note)
        self.assertIn('none declared', note)

    def test_a_declared_tank_count_is_left_alone(self):
        text = 'The recipe needs 3 nutrient tanks, 2 are available.'
        self.assertEqual(assumed_note(text, declared=True), text)


if __name__ == '__main__':
    unittest.main()
