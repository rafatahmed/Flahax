# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Explaining missed targets does not recompute a product's inventory for every cell (#412)."""

import unittest
from unittest import mock

from flahax import engine
from flahax.engine import load_library, recommend


def run_with_missed_targets():
    """Lettuce General (Howard Resh) with no water: every target is explained as conflicting."""
    library = load_library()
    formula = next(f for f in library['formulas'] if f['name'] == 'Lettuce General (Howard Resh)')
    salts = library['salts']
    counted = mock.Mock(wraps=engine.material_inventory)
    with mock.patch.object(engine, 'material_inventory', counted):
        result = recommend(salts, targets=formula['targets'], water={})
    return salts, result, counted.call_count


class DiagnoseInventoryTests(unittest.TestCase):
    def test_the_scenario_misses_a_target_and_explains_it(self):
        _, result, _ = run_with_missed_targets()
        reasons = {item['reason'] for item in result['unmetTargets']}
        self.assertEqual(reasons, {'conflicting_targets'})

    def test_each_product_inventory_is_computed_a_bounded_number_of_times(self):
        salts, _, calls = run_with_missed_targets()
        # Once when the pool is prepared and once when the misses are explained, never once per
        # target and product cell (4,815 calls before the fix).
        self.assertLessEqual(calls, 3 * len(salts))

    def test_a_target_names_the_targets_it_conflicts_with(self):
        _, result, _ = run_with_missed_targets()
        item = next(i for i in result['unmetTargets'] if i['symbol'] == 'Ca')
        self.assertIn('Mg', item['conflictsWith'])


if __name__ == '__main__':
    unittest.main()
