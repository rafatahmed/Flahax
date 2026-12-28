# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""A separate reagent container does not shrink the nutrient stock
batch."""

import unittest
from copy import deepcopy
import json
import tempfile
from pathlib import Path
from flahax.canonical_result import result_statuses
from flahax.batch_request import BatchOptions, run_batch
from flahax.report_html import render_report, render_batch_sheet
from flahax.grower_sheet import render_mix_sheet
from flahax import load_library
from flahax.ph_adjustment import catalogue_ph_reagents
from tests.independent_reagent_support import IndependentReagentCase


class IndependentReagentCapacityTests(IndependentReagentCase):
    def test_reagent_capacity_does_not_reduce_nutrient_stock_fill(self):
        summary = self.summary
        self.assertEqual(summary['volumes']['prepared_litres']['A'], 100)
        self.assertEqual(summary['volumes']['prepared_litres']['B'], 100)
        self.assertEqual(summary['batch_litres'], 10000)

    def test_reagent_dose_is_split_across_ten_fills_at_the_same_ratio(self):
        summary = self.summary
        schedule = summary.get('reagent_preparation') or {}
        self.assertEqual(schedule.get('fills'), 10)
        self.assertEqual(schedule['refills'], 9)
        self.assertEqual(schedule['fill_litres'], 10)
        self.assertEqual(schedule['last_fill_litres'], 10)
        self.assertEqual(schedule['injection_ratio'], 100)
        total = summary['ph']['selected']['volume_ml_per_batch']
        self.assertAlmostEqual(schedule['dose_ml_per_fill'] * 10, total)
        self.assertAlmostEqual(schedule['dose_ml_last_fill'], total / 10)
        for render in (render_report, render_batch_sheet, render_mix_sheet):
            self.assertIn('10 fills total (9 refills)', render(summary))

    def test_equipment_mismatch_suppresses_otherwise_valid_refills(self):
        from flahax.result_wording import reagent_preparation_lines
        from flahax.status_matrix import extend, finding

        summary = deepcopy(self.summary)
        self.assertEqual(summary['reagent_preparation']['status'], 'planned')
        summary['matrix'] = extend(
            summary['matrix'],
            [
                finding(
                    'preparation', 'does_not_fit', 'stock_over_capacity', 'Tank A is too small.'
                )
            ],
        )
        self.assertEqual(reagent_preparation_lines(summary), [])

    def test_blocked_batch_has_no_reagent_preparation_schedule(self):
        summary = run_batch(
            BatchOptions(
                water='ro',
                formula='DEFAULT',
                tank_litres={'A': 100, 'B': 100, 'acid': 10},
                ratio=1e6,
                mode='fill',
            )
        )
        # The stock does not fit the equipment (preparation), the recipe is not blocked, and the
        # reagent amount is refused as a schedule.
        self.assertEqual(summary['status'], 'ready')
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')
        self.assertIsNotNone(summary['ph']['selected'])
        self.assertEqual(summary['reagent_preparation']['status'], 'blocked')
        for render in (render_report, render_batch_sheet, render_mix_sheet):
            self.assertNotIn('Each full fill:', render(summary))

    def test_impossible_liquid_concentrate_is_not_a_preparation_instruction(self):
        # Synthetic legacy report input tests rendering without claiming
        # a valid recipe.
        summary = deepcopy(self.summary)
        summary.pop('export_identity')
        summary.pop('calculation_identity')
        summary['ph']['selected']['volume_ml_per_batch'] = 200000
        for render in (render_report, render_batch_sheet, render_mix_sheet):
            output = render(summary)
            self.assertIn('exceeds the available reagent stock volume', output)
            self.assertNotIn('Each full fill:', output)

    def test_otherwise_usable_batch_reports_reagent_stock_overflow_as_blocked_delivery(self):
        # Tiny nutrient stock concentration avoids a
        # fertilizer-solubility block at this ratio.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            products = [p for p in load_library()['salts'] if p['formula'] == 'KNO3']
            nitric = next(p for p in catalogue_ph_reagents() if p['chemicalFormula'] == 'HNO3')
            for name, value in [
                ('targets', {'K': 0.00001}),
                ('products', products),
                ('reagents', [nitric]),
            ]:
                (root / (name + '.json')).write_text(json.dumps(value))
            summary = run_batch(
                BatchOptions(
                    water='ro',
                    targets=str(root / 'targets.json'),
                    products=str(root / 'products.json'),
                    reagents=str(root / 'reagents.json'),
                    tank_litres={'A': 100, 'B': 100, 'acid': 10},
                    ratio=1e8,
                    mode='fill',
                )
            )
        self.assertEqual(summary['status'], 'requires_review')  # the recipe stands
        self.assertEqual(summary['statuses']['preparation'], 'does_not_fit')
        self.assertIn(
            'reagent_preparation_blocked',
            [f['code'] for f in summary['matrix']['preparation']['findings']],
        )
        self.assertEqual(summary['statuses']['delivery'], 'blocked')
        self.assertEqual(summary['statuses'], result_statuses(summary))
        self.assertEqual(summary['statuses']['stock'], 'does_not_fit')
        self.assertEqual(summary['reagent_preparation']['status'], 'blocked')
        self.assertEqual(summary['stages']['reagent_preparation']['status'], 'blocked')
        self.assertNotIn('dose_ml_per_fill', summary['reagent_preparation'])
        self.assertTrue(any('reagent_preparation:' in w for w in summary['warnings']))


if __name__ == '__main__':
    unittest.main()
