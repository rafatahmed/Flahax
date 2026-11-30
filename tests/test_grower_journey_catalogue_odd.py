# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower journey over the packaged catalogue: formulas at odd positions."""

import unittest

from tests.grower_journey_support import CatalogueFormulaChecks, install_formula_tests


class CatalogueFitOddTests(CatalogueFormulaChecks, unittest.TestCase):
    pass


install_formula_tests(CatalogueFitOddTests, 1)


if __name__ == '__main__':
    unittest.main()
