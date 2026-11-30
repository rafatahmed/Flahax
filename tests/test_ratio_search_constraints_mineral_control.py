# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Ratio search constraints: test_ratio_search_constraints_mineral_control."""

import unittest
from flahax import search_ratio_recipe
from tests.ratio_search_support import SearchConstraintCase


class MineralControlTests(SearchConstraintCase):
    def test_mineral_control_preserves_all_anchor_nutrient_and_uncertainty_limits(self):
        from tests.ratio_allocation_cases import base_request

        request = base_request()
        request.pop('counted_mmol_l')
        # Deliberately stricter mineral reserve; nutrient/uncertainty
        # limits unchanged.
        request['saturation_margin'] = 1.4
        result = search_ratio_recipe(
            **request, strength_range=[1.2, 1.24], scan_points=3, strength_tolerance=0.005
        )
        self.assertEqual(result['status'], 'found')
        evidence = result['observed_strength_limit']
        self.assertEqual(evidence['status'], 'identified')
        self.assertEqual(
            [r['name'] for r in evidence['violations'] if r['kind'] == 'mineral_saturation'],
            ['Hydroxylapatite'],
        )
        self.assertFalse(any(r['kind'] == 'nutrient_ceiling' for r in evidence['violations']))
        self.assertEqual(result['recipe']['nutrient_ceiling_reserve']['fraction'], 0.05)


if __name__ == '__main__':
    unittest.main()
