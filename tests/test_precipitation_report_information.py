# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Precipitation report: test_precipitation_report_information."""

import json
import unittest
from flahax.saturation_policy import FERROUS_IRON_ADVISORY
from tests.precipitation_report_support import PrecipitationReportCase


class PrecipitationReportTests(PrecipitationReportCase):
    def test_slow_forming_phases_are_information_and_the_recipe_is_produced(self):
        chemistry = self.default['chemistry']
        information = {row['phase']: row for row in chemistry['information']}
        self.assertEqual(
            information['MnHPO4']['basis'],
            'unmeasured constant (Plummer et al. 1976 program data)',
        )
        self.assertEqual(
            information['Hydroxylapatite']['basis'],
            'database constant (minteq.v4), not individually reviewed',
        )
        self.assertEqual(chemistry['risk'], [])
        self.assertTrue(self.default['formulation']['salts'])

    def test_a_supersaturated_phase_no_longer_rejects_every_reagent(self):
        stage = self.default['stages']['ph_adjustment']
        self.assertNotEqual(stage['status'], 'blocked')
        self.assertNotEqual(stage['error_code'], 'no_acceptable_reagent')
        self.assertTrue(self.default['ph']['candidates'])
        self.assertNotIn('precipitation_risk', json.dumps(self.default['ph']['candidates']))

    def test_vivianite_is_information_with_the_iron_advisory(self):
        chemistry = self.default['chemistry']
        self.assertIn('Vivianite', [row['phase'] for row in chemistry['information']])
        self.assertIn(FERROUS_IRON_ADVISORY, chemistry['advisories'])
        self.assertIn(FERROUS_IRON_ADVISORY, self.default['warnings'])

    def test_a_recipe_with_only_information_phases_is_assessed(self):
        self.assertEqual(self.default['statuses']['phase'], 'assessed')


if __name__ == '__main__':
    unittest.main()
