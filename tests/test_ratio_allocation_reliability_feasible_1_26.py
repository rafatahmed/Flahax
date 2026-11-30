# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""N1: the independently witnessed allocation case 'feasible_1.26' (about two minutes)."""

import unittest

from tests.ratio_allocation_support import install_cases


class AllocationReliabilityFeasible126Tests(unittest.TestCase):
    pass


install_cases(AllocationReliabilityFeasible126Tests, ['feasible_1.26'])


if __name__ == '__main__':
    unittest.main()
