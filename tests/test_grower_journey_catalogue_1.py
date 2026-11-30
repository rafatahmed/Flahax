# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower journey over the packaged catalogue, part 1 of 4 (about two minutes)."""

import unittest

from flahax.engine import load_library
from tests.grower_journey_support import CatalogueFormulaChecks, install_formula_tests


class CatalogueFitPart1Tests(CatalogueFormulaChecks, unittest.TestCase):
    def test_catalogue_formula_inventory(self):
        names = [formula['name'] for formula in load_library()['formulas']]
        self.assertEqual(len(names), 13)
        self.assertEqual(len(set(names)), 13)


install_formula_tests(CatalogueFitPart1Tests, 1)


if __name__ == '__main__':
    unittest.main()
