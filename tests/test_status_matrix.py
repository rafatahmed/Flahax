# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The status matrix: a verdict per cell, a recipe verdict, a separate preparation verdict."""

import unittest

from flahax.delivery_contracts import DeliveryError
from flahax.status_matrix import CELLS, assemble, extend, finding, recipe_verdict


class MatrixTests(unittest.TestCase):
    def test_no_findings_is_ready_and_fits(self):
        matrix = assemble([])
        self.assertEqual(matrix['recipe'], 'ready')
        self.assertEqual(matrix['preparation']['state'], 'fits')
        for cell in CELLS:
            self.assertEqual(matrix['cells'][cell], {'state': 'ready', 'findings': []})

    def test_review_in_one_cell_makes_recipe_review(self):
        matrix = assemble([finding('target_fit', 'requires_review', 'target_missed', 'S -41 %')])
        self.assertEqual(matrix['cells']['target_fit']['state'], 'requires_review')
        self.assertEqual(matrix['cells']['chemical_stability']['state'], 'ready')
        self.assertEqual(matrix['recipe'], 'requires_review')
        self.assertEqual(recipe_verdict(matrix), 'requires_review')

    def test_block_is_never_downgraded_by_review(self):
        matrix = assemble(
            [
                finding('model_basis', 'requires_review', 'ph_not_planned', 'pH not planned'),
                finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'Na over'),
                finding('target_fit', 'requires_review', 'target_missed', 'K short'),
            ]
        )
        self.assertEqual(matrix['recipe'], 'blocked')
        self.assertEqual(matrix['cells']['target_fit']['state'], 'blocked')
        self.assertEqual(len(matrix['cells']['target_fit']['findings']), 2)
        self.assertEqual(matrix['cells']['model_basis']['state'], 'requires_review')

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
                finding('target_fit', 'requires_review', 'target_missed', 'a'),
                finding('chemical_stability', 'requires_review', 'precipitation_risk', 'b'),
                finding('model_basis', 'requires_review', 'ph_not_planned', 'c'),
            ]
        )
        for cell in CELLS:
            self.assertEqual(len(matrix['cells'][cell]['findings']), 1, cell)
        self.assertEqual(matrix['recipe'], 'requires_review')

    def test_invalid_level_for_cell_is_refused(self):
        for cell, level in (
            ('preparation', 'blocked'),
            ('preparation', 'requires_review'),
            ('target_fit', 'does_not_fit'),
            ('model_basis', 'not_verified'),
            ('nowhere', 'requires_review'),
        ):
            with self.subTest(cell=cell, level=level), self.assertRaises(DeliveryError) as caught:
                finding(cell, level, 'code', 'message')
            self.assertEqual(caught.exception.code, 'invalid_finding')

    def test_assemble_refuses_a_finding_that_was_not_built_by_finding(self):
        with self.assertRaises(DeliveryError) as caught:
            assemble([{'cell': 'target_fit', 'level': 'banana', 'code': 'x', 'message': 'y'}])
        self.assertEqual(caught.exception.code, 'invalid_finding')

    def test_extend_adds_findings_and_reassembles(self):
        matrix = assemble([finding('target_fit', 'requires_review', 'target_missed', 'a')])
        extended = extend(
            matrix, [finding('preparation', 'does_not_fit', 'reagent_preparation_blocked', 'b')]
        )
        self.assertEqual(extended['preparation']['state'], 'does_not_fit')
        self.assertEqual(extended['recipe'], 'requires_review')
        self.assertEqual(len(extended['cells']['target_fit']['findings']), 1)
        self.assertEqual(matrix['preparation']['state'], 'fits')  # the input is not changed

    def test_the_worst_finding_comes_first(self):
        matrix = assemble(
            [
                finding('target_fit', 'requires_review', 'target_missed', 'a'),
                finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'b'),
                finding('preparation', 'not_verified', 'solubility_not_checked', 'c'),
                finding('preparation', 'does_not_fit', 'too_many_tanks', 'd'),
            ]
        )
        self.assertEqual(
            matrix['cells']['target_fit']['findings'][0]['code'], 'declared_maximum_exceeded'
        )
        self.assertEqual(matrix['preparation']['findings'][0]['code'], 'too_many_tanks')


if __name__ == '__main__':
    unittest.main()
