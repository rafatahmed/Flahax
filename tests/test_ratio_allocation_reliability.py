# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""N1: the independently witnessed allocation cases that run quickly.

The five heavy cases are in their own modules (see ``ratio_allocation_support``).
"""

import unittest

from tests.ratio_allocation_cases import cases
from tests.ratio_allocation_support import HEAVY_CASES, install_cases


class AllocationReliabilityTests(unittest.TestCase):
    def test_the_heavy_cases_are_the_cases_with_their_own_modules(self):
        # A renamed or removed heavy case must not silently drop its module's only test.
        names = {case[0] for case in cases()}
        self.assertTrue(set(HEAVY_CASES) <= names)


install_cases(AllocationReliabilityTests)


if __name__ == '__main__':
    unittest.main()
