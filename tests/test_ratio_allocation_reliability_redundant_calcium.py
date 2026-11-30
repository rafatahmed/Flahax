# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""N1: the independently witnessed allocation case 'redundant_calcium' (about two minutes)."""

import unittest

from tests.ratio_allocation_support import install_cases


class AllocationReliabilityRedundantCalciumTests(unittest.TestCase):
    pass


install_cases(AllocationReliabilityRedundantCalciumTests, ['redundant_calcium'])


if __name__ == '__main__':
    unittest.main()
