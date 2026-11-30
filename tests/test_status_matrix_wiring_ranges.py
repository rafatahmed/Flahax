# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Status matrix wiring: test_status_matrix_wiring_ranges."""

import json
from pathlib import Path
import unittest
from tests.status_matrix_support import RecipeVerdictCase, WELL, batch, codes


class RecipeVerdictRangeTests(RecipeVerdictCase):
    def test_a_miss_inside_a_declared_range_is_not_a_target_miss(self):
        summary = batch(range_percent=5)
        deviation = summary['deviation_ranges']
        self.assertTrue(deviation['allInside'])
        self.assertNotIn('target_missed', codes(summary, 'target_fit'))

    def test_more_tanks_needed_than_declared_keeps_the_recipe_unblocked(self):
        summary = batch(available_tanks=1)
        self.assertEqual(summary['tanks']['required_tanks'], 2)
        self.assertEqual(summary['status'], 'ready')
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')
        self.assertIn('too_many_tanks', codes(summary, 'preparation'))

    def test_a_miss_outside_a_declared_range_is_still_a_target_miss(self):
        summary = batch(range_percent=0.0001)
        self.assertFalse(summary['deviation_ranges']['allInside'])
        self.assertIn('target_missed', codes(summary, 'target_fit'))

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


if __name__ == '__main__':
    unittest.main()
