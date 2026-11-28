# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The status matrix: a verdict per cell, a recipe verdict, a separate preparation verdict."""

import unittest

from flahax.delivery_contracts import DeliveryError
from flahax.status_matrix import CELLS, assemble, finding, recipe_verdict


class MatrixTests(unittest.TestCase):
    def test_no_findings_is_ready_and_fits(self):
        matrix = assemble([])
        self.assertEqual(matrix['recipe'], 'ready')
        self.assertEqual(matrix['preparation']['state'], 'fits')
        for cell in CELLS:
            self.assertEqual(matrix['cells'][cell], {'state': 'ready', 'findings': []})

    def test_review_in_one_cell_makes_recipe_review(self):
        matrix = assemble([finding('target_fit', 'review', 'target_missed', 'S -41 %')])
        self.assertEqual(matrix['cells']['target_fit']['state'], 'review')
        self.assertEqual(matrix['cells']['chemical_stability']['state'], 'ready')
        self.assertEqual(matrix['recipe'], 'review')
        self.assertEqual(recipe_verdict(matrix), 'review')

    def test_block_is_never_downgraded_by_review(self):
        matrix = assemble(
            [
                finding('model_basis', 'review', 'ph_not_planned', 'pH not planned'),
                finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'Na over'),
                finding('target_fit', 'review', 'target_missed', 'K short'),
            ]
        )
        self.assertEqual(matrix['recipe'], 'blocked')
        self.assertEqual(matrix['cells']['target_fit']['state'], 'blocked')
        self.assertEqual(len(matrix['cells']['target_fit']['findings']), 2)
        self.assertEqual(matrix['cells']['model_basis']['state'], 'review')

    def test_preparation_does_not_fit_leaves_recipe_ready(self):
        matrix = assemble(
            [finding('preparation', 'does_not_fit', 'too_many_tanks', 'needs 3, declared 2')]
        )
        self.assertEqual(matrix['recipe'], 'ready')
        self.assertEqual(matrix['preparation']['state'], 'does_not_fit')
        self.assertEqual(matrix['preparation']['findings'][0]['code'], 'too_many_tanks')

    def test_not_verified_preparation_is_worse_than_fits_and_better_than_does_not_fit(self):
        unchecked = finding('preparation', 'not_verified', 'solubility_not_checked', 'x')
        verified = assemble([unchecked])
        self.assertEqual(verified['preparation']['state'], 'not_verified')
        both = assemble(
            [
                finding('preparation', 'not_verified', 'solubility_not_checked', 'x'),
                finding('preparation', 'does_not_fit', 'stock_over_capacity', 'y'),
            ]
        )
        self.assertEqual(both['preparation']['state'], 'does_not_fit')

    def test_every_kind_is_listed(self):
        matrix = assemble(
            [
                finding('target_fit', 'review', 'target_missed', 'a'),
                finding('chemical_stability', 'review', 'precipitation_risk', 'b'),
                finding('model_basis', 'review', 'ph_not_planned', 'c'),
            ]
        )
        for cell in CELLS:
            self.assertEqual(len(matrix['cells'][cell]['findings']), 1, cell)
        self.assertEqual(matrix['recipe'], 'review')

    def test_invalid_level_for_cell_is_refused(self):
        for cell, level in (
            ('preparation', 'blocked'),
            ('preparation', 'review'),
            ('target_fit', 'does_not_fit'),
            ('model_basis', 'not_verified'),
            ('nowhere', 'review'),
        ):
            with self.subTest(cell=cell, level=level), self.assertRaises(DeliveryError) as caught:
                finding(cell, level, 'code', 'message')
            self.assertEqual(caught.exception.code, 'invalid_finding')

    def test_assemble_refuses_a_finding_that_was_not_built_by_finding(self):
        with self.assertRaises(DeliveryError) as caught:
            assemble([{'cell': 'target_fit', 'level': 'banana', 'code': 'x', 'message': 'y'}])
        self.assertEqual(caught.exception.code, 'invalid_finding')


if __name__ == '__main__':
    unittest.main()
