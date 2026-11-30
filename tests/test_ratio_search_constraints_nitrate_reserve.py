# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Ratio search constraints: test_ratio_search_constraints_nitrate_reserve."""

import unittest
from flahax import search_ratio_recipe
from tests.ratio_search_support import SearchConstraintCase


class NitrateReserveTests(SearchConstraintCase):
    def test_nitrate_reserve_not_highest_si_mineral_controls_observed_boundary(self):
        from tests.ratio_allocation_cases import base_request

        request = base_request()
        request.pop('counted_mmol_l')
        result = search_ratio_recipe(
            **request,
            strength_range=[1.2680127620697021, 1.268019676208496],
            scan_points=3,
            strength_tolerance=1e-5,
        )
        self.assertEqual(result['status'], 'found')
        evidence = result['observed_strength_limit']
        self.assertEqual(evidence['status'], 'identified')
        rows = [r for r in evidence['violations'] if r['kind'] == 'nutrient_ceiling']
        self.assertEqual([r['name'] for r in rows], ['N_NO3'])
        self.assertAlmostEqual(rows[0]['limit'], 5.7, places=12)
        self.assertGreater(rows[0]['value'], 5.7)
        self.assertEqual(result['highest_si_phase'], 'Hydroxylapatite')
        self.assertFalse(any(r['kind'] == 'mineral_saturation' for r in evidence['violations']))


if __name__ == '__main__':
    unittest.main()
