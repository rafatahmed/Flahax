# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""pH inputs: test_ph_inputs_zero_alkalinity."""

import unittest
from tests.ph_inputs_support import PhInputCase, WELL


class PhInputZeroAlkalinityTests(PhInputCase):
    def test_a_measured_zero_alkalinity_is_calculated(self):
        summary = self.summary(dict(mg_per_litre=dict(WELL, HCO3=0)))
        self.assertEqual(summary['stages']['chemistry']['status'], 'calculated')


if __name__ == '__main__':
    unittest.main()
