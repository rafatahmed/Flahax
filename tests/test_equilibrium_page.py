# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The equilibrium page states the constants its reference solvers use."""

import re
import unittest
from pathlib import Path

from flahax import equilibrium, fertilizer_equilibrium

PAGE = Path(__file__).resolve().parents[1] / 'docs/site/models/equilibrium-kernel.md'
ROWS = {
    'Calcite': 'LOG_K_CALCITE_25C',
    'CaSO4(aq) association': 'LOG_BETA_CASO4_25C',
    'Gypsum': 'LOG_K_GYPSUM_25C',
    'Anhydrite': 'LOG_K_ANHYDRITE_25C',
}


class EquilibriumPageTests(unittest.TestCase):
    def test_the_constants_table_matches_the_solvers(self):
        page = PAGE.read_text(encoding='utf-8')
        for label, name in ROWS.items():
            with self.subTest(constant=label):
                quoted = re.search(rf'^\| {re.escape(label)} \| (-?[\d.]+) \|', page, re.M)
                self.assertIsNotNone(quoted, f'no table row for {label}')
                self.assertEqual(float(quoted.group(1)), getattr(equilibrium, name))

    def test_the_main_chemistry_values_are_the_ones_quoted(self):
        page = re.sub(r'\s+', ' ', PAGE.read_text(encoding='utf-8'))
        self.assertIn(
            f'calcite {fertilizer_equilibrium.LOG_K_CALCITE} and CaSO4(aq) '
            f'{fertilizer_equilibrium.LOG_BETA_CASO4}',
            page,
        )


if __name__ == '__main__':
    unittest.main()
