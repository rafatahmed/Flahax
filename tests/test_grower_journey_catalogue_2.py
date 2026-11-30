# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower journey over the packaged catalogue, part 2 of 4 (about two minutes)."""

import unittest

from tests.grower_journey_support import CatalogueFormulaChecks, install_formula_tests


class CatalogueFitPart2Tests(CatalogueFormulaChecks, unittest.TestCase):
    pass


install_formula_tests(CatalogueFitPart2Tests, 2)


if __name__ == '__main__':
    unittest.main()
