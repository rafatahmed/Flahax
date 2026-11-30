# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""pH inputs: test_ph_inputs_ro_and_conditions."""

import unittest
from tests.ph_inputs_support import PhInputCase


class PhInputRoAndConditionsTests(PhInputCase):
    def test_ro_water_calculates_the_ph_with_nothing_declared(self):
        summary = self.summary('ro')
        self.assertEqual(summary['stages']['chemistry']['status'], 'calculated')

    def test_the_stated_model_conditions_are_in_the_summary(self):
        assumptions = self.summary('ro')['assumptions']
        for text in (
            'Closed carbon: the mixed tank does not exchange CO2 with air.',
            'Chemistry at 25 °C only.',
            '1 L of solution is taken as 1 kg of water.',
        ):
            self.assertIn(text, assumptions)


if __name__ == '__main__':
    unittest.main()
