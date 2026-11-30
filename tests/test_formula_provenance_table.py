# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The formula provenance table and the adaptation records agree with the catalogue (#390).

Every packaged formula has one row and one state, every formula that is "confirmed with
adaptations" is listed in the adaptation records, and every stored value in those records equals
the catalogue's, so the page cannot drift from the data the way a stored calcium of 400 or a
sulfur of 360 once did.
"""

from pathlib import Path
import re
import unittest

from flahax import load_library

PAGE = (
    Path(__file__).resolve().parents[1]
    / 'docs'
    / 'site'
    / 'agronomist'
    / 'formula-and-products.md'
)
STATES = {'confirmed', 'confirmed with adaptations', 'candidate source'}
SYMBOL = {'N': 'N_NO3'}


def table_after(text, header):
    """The rows of the markdown table whose header line starts with ``header``, as cell lists."""
    lines = text.split('\n')
    start = next(i for i, line in enumerate(lines) if line.startswith(header))
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith('|'):
            break
        rows.append([cell.strip() for cell in line.strip().strip('|').split('|')])
    return rows


def short(name):
    """'Tomato Stage.1 - 10-14 days (Howard Resh)' -> 'Tomato Stage.1'."""
    return re.match(r'^(.*?)(?: \(| - |$)', name).group(1)


def names_in(cell):
    """The formulas named in an adaptation-record cell ('Tomato Stage.1, 2, 3' names three)."""
    if cell.startswith('Tomato Stage.'):
        return ['Tomato Stage.1', 'Tomato Stage.2', 'Tomato Stage.3']
    return [name.strip() for name in cell.split(', ')]


class ProvenanceTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = PAGE.read_text(encoding='utf-8')
        cls.formulas = {f['name']: f['targets'] for f in load_library()['formulas']}
        cls.rows = table_after(text, '| Formula | Stored N forms | State |')
        cls.records = table_after(text, '| Formula | Nutrient | Stored | Source value |')

    def test_every_packaged_formula_has_exactly_one_row_and_a_known_state(self):
        names = [row[0] for row in self.rows]
        self.assertEqual(sorted(names), sorted(self.formulas))
        self.assertEqual(len(names), len(set(names)))
        for row in self.rows:
            self.assertIn(row[2], STATES, row[0])

    def test_the_stored_nitrogen_forms_in_the_table_are_the_catalogue_values(self):
        for row in self.rows:
            targets = self.formulas[row[0]]
            self.assertEqual(row[1], f'{targets["N_NO3"]:g} / {targets["N_NH4"]:g}', row[0])

    def test_a_formula_with_adaptations_is_listed_and_a_confirmed_one_is_not(self):
        listed = {short(name) for row in self.records for name in names_in(row[0])}
        for row in self.rows:
            if row[2] == 'confirmed with adaptations':
                self.assertIn(short(row[0]), listed, row[0])
            if row[2] == 'confirmed':
                self.assertNotIn(short(row[0]), listed, row[0])

    def test_every_stored_value_in_the_adaptation_records_is_the_catalogue_value(self):
        by_short = {short(name): targets for name, targets in self.formulas.items()}
        checked = 0
        for formula, nutrient, stored, *_ in self.records:
            names = names_in(formula)
            symbols = [SYMBOL.get(s, s) for s in nutrient.split(', ')]
            values = [float(v) for v in stored.split(', ')]
            for index, name in enumerate(names):
                if len(values) == len(symbols):
                    pairs = zip(symbols, values)
                else:  # one nutrient, one value per formula (the three tomato stages)
                    pairs = [(symbols[0], values[index])]
                for symbol, value in pairs:
                    self.assertAlmostEqual(
                        by_short[name][symbol], value, delta=5e-5, msg=(name, symbol)
                    )
                    checked += 1
        self.assertGreater(checked, 40)


if __name__ == '__main__':
    unittest.main()
