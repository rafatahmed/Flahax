# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Independent reagent capacity: test_independent_reagent_capacity_fills."""

import unittest
from flahax.batch_request import BatchOptions, run_batch
from flahax.report_html import render_report, render_batch_sheet
from flahax.grower_sheet import render_mix_sheet
from tests.independent_reagent_support import IndependentReagentCase


class IndependentReagentFillTests(IndependentReagentCase):
    def test_unequal_nutrient_tanks_name_the_limiting_tank_not_the_reagent_container(self):
        summary = run_batch(
            BatchOptions(
                water='ro',
                formula='DEFAULT',
                tank_litres={'A': 100, 'B': 200, 'acid': 10},
                ratio=100,
                mode='fill',
            )
        )
        self.assertEqual(summary['batch_litres'], 10000)
        self.assertEqual(summary['volumes']['prepared_litres'], {'A': 100, 'B': 100, 'acid': 10})
        sheet = render_mix_sheet(summary)
        self.assertIn('your 100 L tank A sets the batch', sheet)
        self.assertNotIn('reagent container sets the batch', sheet)
        self.assertIn('10 fills total (9 refills)', sheet)

    def test_once_mode_scales_the_last_partial_reagent_fill(self):
        summary = run_batch(
            BatchOptions(
                water='ro',
                formula='DEFAULT',
                tank_litres={'A': 100, 'B': 100, 'acid': 10},
                ratio=100,
                mode='once',
                irrigation_litres=2500,
            )
        )
        schedule = summary['reagent_preparation']
        self.assertEqual(summary['volumes']['prepared_litres'], {'A': 25, 'B': 25, 'acid': 10})
        self.assertEqual(schedule['fills'], 3)
        self.assertEqual(schedule['refills'], 2)
        self.assertEqual(schedule['last_fill_litres'], 5)
        self.assertAlmostEqual(schedule['dose_ml_last_fill'], schedule['dose_ml_per_fill'] / 2)
        self.assertAlmostEqual(
            2 * schedule['dose_ml_per_fill'] + schedule['dose_ml_last_fill'],
            summary['ph']['selected']['volume_ml_per_batch'],
        )
        for render in (render_report, render_batch_sheet, render_mix_sheet):
            self.assertIn('Final partial fill:', render(summary))
            self.assertIn('make up to 5 L', render(summary))


if __name__ == '__main__':
    unittest.main()
