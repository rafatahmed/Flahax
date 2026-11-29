# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""A batch accepts a 10 % range and compares stock solubility at 20 degrees by default."""

import unittest

from flahax.batch_request import BatchOptions, _deviation_ranges, run_batch

LIMITS = [('N_NH4', 15.0), ('Na', 5.0)]


class DefaultRangeTests(unittest.TestCase):
    def test_a_ten_percent_range_applies_when_none_is_given(self):
        spec = _deviation_ranges(BatchOptions(water='ro'))
        self.assertEqual((spec['percent'], spec['overrides'], spec['mode']), (10.0, {}, 'assess'))

    def test_zero_percent_turns_the_range_off(self):
        self.assertIsNone(_deviation_ranges(BatchOptions(water='ro', range_percent=0)))

    def test_a_given_percentage_replaces_the_default(self):
        spec = _deviation_ranges(BatchOptions(water='ro', range_percent=5.0))
        self.assertEqual(spec['percent'], 5.0)

    def test_a_nutrient_override_keeps_the_default_for_the_others(self):
        spec = _deviation_ranges(BatchOptions(water='ro', ranges=['K=2%:5%']))
        self.assertEqual(spec['percent'], 10.0)
        self.assertIn('K', spec['overrides'])

    def test_zero_percent_with_an_override_leaves_only_the_override(self):
        spec = _deviation_ranges(BatchOptions(water='ro', range_percent=0, ranges=['K=2%:5%']))
        self.assertIsNone(spec['percent'])
        self.assertIn('K', spec['overrides'])

    def test_a_mix_inside_the_default_range_is_ready_without_declaring_one(self):
        summary = run_batch(
            BatchOptions(
                water='ro',
                formula='Cucumber (Howard Resh)',
                ratio=100,
                ph=6.0,
                volume=10000.0,
                limit=LIMITS,
            )
        )
        self.assertEqual(summary['status'], 'ready')
        self.assertEqual(summary['deviation_ranges']['percent'], 10.0)

    def test_turning_the_range_off_brings_the_misses_back(self):
        summary = run_batch(
            BatchOptions(
                water='ro',
                formula='Cucumber (Howard Resh)',
                ratio=100,
                ph=6.0,
                volume=10000.0,
                limit=LIMITS,
                range_percent=0,
            )
        )
        self.assertEqual(summary['status'], 'requires_review')
        self.assertIn(
            'target_missed',
            [f['code'] for f in summary['matrix']['cells']['target_fit']['findings']],
        )


class DefaultTemperatureTests(unittest.TestCase):
    def test_the_stock_temperature_defaults_to_twenty_degrees(self):
        self.assertEqual(BatchOptions(water='ro').temperature_c, 20)

    def test_a_default_batch_checks_solubility_at_twenty_degrees(self):
        summary = run_batch(BatchOptions(water='ro', formula='Cucumber (Howard Resh)', ratio=100))
        self.assertEqual(summary['tanks']['temperature_c'], 20)
        # products recorded at 20 degrees match the tank
        text = ' '.join(x['message'] for x in summary['matrix']['preparation']['findings'])
        self.assertNotIn('(20 °C)', text)


if __name__ == '__main__':
    unittest.main()
