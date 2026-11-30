# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Precipitation in a batch run (decisions G12-G14): reported by
evidence, never a refusal."""

import unittest
from tests.precipitation_report_support import run


class BrushiteReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.neutral = run('--ph', '6.5')

    def test_brushite_above_saturation_labels_the_recipe_without_refusing_it(self):
        chemistry = self.neutral['chemistry']
        self.assertEqual([row['phase'] for row in chemistry['risk']], ['CaHPO4:2H2O'])
        self.assertAlmostEqual(chemistry['risk'][0]['si'], 0.16, places=2)
        self.assertIn(
            'The recipe carries a precipitation risk: CaHPO4:2H2O SI 0.16.',
            self.neutral['warnings'],
        )
        self.assertNotEqual(self.neutral['stages']['ph_adjustment']['status'], 'blocked')
        self.assertEqual(self.neutral['statuses']['phase'], 'requires_review')


if __name__ == '__main__':
    unittest.main()
