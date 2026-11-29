# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""An incidental nutrient needs review only for the part the products add (#383)."""

import json
from pathlib import Path
import tempfile
import unittest

from flahax.batch_request import BatchOptions, run_batch
from flahax.nutrient_acceptance import NEGLIGIBLE_PRODUCT_SHARE, review_rows

ROWS = [
    {
        'symbol': 'Na',
        'ppm': 219.0,
        'target': None,
        'maximumPpm': None,
        'assessment': 'requires_review',
    },
    {
        'symbol': 'Cl',
        'ppm': 319.0,
        'target': None,
        'maximumPpm': None,
        'assessment': 'requires_review',
    },
    {'symbol': 'Zn', 'ppm': 1.0, 'target': None, 'maximumPpm': 2.0, 'assessment': 'within_limit'},
]


class ReviewRowsTests(unittest.TestCase):
    def symbols(self, water):
        return [r['symbol'] for r in review_rows(ROWS, water)]

    def test_without_a_water_analysis_every_row_needing_review_stays(self):
        self.assertEqual(self.symbols(None), ['Na', 'Cl'])
        self.assertEqual(self.symbols({}), ['Na', 'Cl'])

    def test_an_ion_that_comes_only_from_the_water_needs_no_maximum(self):
        self.assertEqual(self.symbols({'Na': 219.0, 'Cl': 319.0}), [])

    def test_a_negligible_product_share_needs_no_maximum(self):
        share = NEGLIGIBLE_PRODUCT_SHARE * 219.0 * 0.5
        self.assertEqual(self.symbols({'Na': 219.0 - share, 'Cl': 319.0}), [])

    def test_a_product_share_above_the_threshold_still_needs_review(self):
        share = NEGLIGIBLE_PRODUCT_SHARE * 219.0 * 2
        self.assertEqual(self.symbols({'Na': 219.0 - share, 'Cl': 319.0}), ['Na'])

    def test_an_ion_with_no_water_share_still_needs_review(self):
        self.assertEqual(self.symbols({'Na': 0.0, 'Cl': 0.0}), ['Na', 'Cl'])

    def test_a_declared_maximum_is_never_affected(self):
        rows = [dict(ROWS[0], maximumPpm=250.0, assessment='within_limit')]
        self.assertEqual(review_rows(rows, {'Na': 219.0}), [])


WATER = {
    'id': 'hard-water',
    'measured_ph': 7.5,
    'mg_per_litre': {
        'Ca': 60.12,
        'Mg': 19.44,
        'K': 0,
        'Na': 218.43,
        'Cl': 319.05,
        'S': 32.06,
        'N_NO3': 0,
        'N_NH4': 0,
        'P': 0,
        'HCO3': 183.05,
        'Fe': 0.0726,
        'B': 0.1081,
        'Cu': 0.0127,
        'Zn': 0.0719,
        'Mn': 0.1099,
        'Mo': 0,
    },
}
TARGETS = {
    'N_NO3': 210.1,
    'N_NH4': 14.0,
    'P': 37.2,
    'K': 273.7,
    'Ca': 160.3,
    'Mg': 36.5,
    'S': 51.3,
    'Fe': 0.838,
    'B': 0.324,
    'Cu': 0.0635,
    'Zn': 0.327,
    'Mn': 0.549,
    'Mo': 0.096,
}


class HardWaterBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / 'water.json').write_text(json.dumps(WATER), encoding='utf-8')
        (root / 'targets.json').write_text(json.dumps(TARGETS), encoding='utf-8')
        options = dict(
            water=str(root / 'water.json'),
            targets=str(root / 'targets.json'),
            volume=10000.0,
            ratio=100,
            ph=6.0,
            acid=['HNO3:0.65:1.3'],
        )
        cls.summary = run_batch(BatchOptions(**options))
        cls.with_maximum = run_batch(BatchOptions(**options, limit=[('Na', 100.0)]))

    def test_sodium_and_chloride_from_the_water_do_not_ask_for_a_maximum(self):
        codes = [f['code'] for f in self.summary['matrix']['cells']['target_fit']['findings']]
        self.assertNotIn('incidental_no_maximum', codes)
        self.assertEqual(self.summary['status'], 'ready')

    def test_the_water_ions_are_still_reported_with_their_source(self):
        rows = {r['symbol']: r for r in self.summary['formulation']['rows']}
        self.assertEqual(rows['Cl']['source'], ['water'])
        self.assertAlmostEqual(rows['Cl']['final'], 319.05, places=1)

    def test_a_declared_maximum_below_the_water_is_still_exceeded(self):
        self.assertEqual(self.with_maximum['status'], 'blocked')
        self.assertTrue(
            any(
                f['code'] == 'declared_maximum_exceeded'
                for f in self.with_maximum['matrix']['cells']['target_fit']['findings']
            )
        )


if __name__ == '__main__':
    unittest.main()
