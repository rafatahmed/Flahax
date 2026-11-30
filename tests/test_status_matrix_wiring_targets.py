# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Status matrix wiring: test_status_matrix_wiring_targets."""

import unittest
from tests.status_matrix_support import RecipeVerdictCase, batch, codes


class RecipeVerdictTargetTests(RecipeVerdictCase):
    def test_an_incidental_nutrient_without_a_maximum_still_means_review(self):
        # the default amounts of ammonium and sodium are off here: this is the no-maximum path
        summary = batch(
            formula=None,
            targets=self.exact_targets(),
            ammonium_allowance_percent=0,
            trace_sodium_mg_per_l=0,
        )
        self.assertIn('incidental_no_maximum', codes(summary, 'target_fit'))
        self.assertEqual(summary['status'], 'requires_review')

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

    def test_stock_over_capacity_is_a_preparation_finding_only(self):
        summary = batch(available_tanks=2, tank_capacities=[0.5, 0.5])
        self.assertEqual(summary['status'], 'ready')
        self.assertIn('stock_over_capacity', codes(summary, 'preparation'))
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')


if __name__ == '__main__':
    unittest.main()
