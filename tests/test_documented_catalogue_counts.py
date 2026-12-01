# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Every catalogue count stated in the documentation is the catalogue's own count (#409).

The README, the formula page, the method page and the packaged user guide each state how many
products, fertilizers, pH products, formulas or unsourced products the library holds. When a
product was added the counts stayed at their old values; this test fails when any of them and the
data disagree, so the next addition cannot leave a stale number behind.
"""

from pathlib import Path
import re
import unittest

from flahax import load_library

ROOT = Path(__file__).resolve().parents[1]


def text(relative):
    return ' '.join((ROOT / relative).read_text(encoding='utf-8').split())


def numbers(relative, pattern):
    """The integers captured by ``pattern`` in the (whitespace-normalised) text of a file."""
    matches = re.findall(pattern, text(relative))
    if not matches:
        raise AssertionError(f'{relative}: no statement matches {pattern!r}')
    return [tuple(int(n) for n in m) if isinstance(m, tuple) else (int(m),) for m in matches]


class DocumentedCatalogueCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = load_library()
        salts = library['salts']
        cls.products = len(salts)
        cls.ph = sum(1 for s in salts if s.get('role') == 'ph_reagent')
        cls.fertilizers = cls.products - cls.ph
        cls.unsourced = sum(1 for s in salts if not s.get('source'))
        cls.formulas = len(library['formulas'])

    def test_the_readme_equilibrium_row_counts_the_catalogue_products(self):
        found = numbers('README.md', r'all (\d+) catalogue products')
        self.assertEqual(found, [(self.products,)])

    def test_the_readme_credits_count_fertilizers_ph_products_and_formulas(self):
        found = numbers(
            'README.md', r'(\d+) fertilizers, (\d+) pH products and (\d+) crop formulas'
        )
        self.assertEqual(found, [(self.fertilizers, self.ph, self.formulas)])

    def test_the_formula_page_counts_products_formulas_and_unsourced_products(self):
        page = 'docs/site/agronomist/formula-and-products.md'
        self.assertEqual(
            numbers(page, r'contains (\d+) products and (\d+) formulas'),
            [(self.products, self.formulas)],
        )
        self.assertEqual(
            numbers(page, r'(\d+) have no product-level `source` value'), [(self.unsourced,)]
        )

    def test_the_method_page_counts_the_salts_key(self):
        found = numbers(
            'docs/site/models/method.md',
            r'`salts` \| (\d+) \| (\d+) fertilizers and (\d+) products declared as pH reagents',
        )
        self.assertEqual(found, [(self.products, self.fertilizers, self.ph)])

    def test_the_packaged_user_guide_counts_formulas_products_and_pH_products(self):
        found = numbers(
            'src/flahax/data/USER_GUIDE.md',
            r'(\d+) crop formulas and (\d+) products, (\d+) fertilizers and (\d+) pH products',
        )
        self.assertEqual(found, [(self.formulas, self.products, self.fertilizers, self.ph)])


if __name__ == '__main__':
    unittest.main()
