# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Small ammonium and sodium amounts from the products need no declared maximum (#395)."""

import re
import unittest

from flahax.batch_request import BatchOptions, DeliveryError, run_batch
from flahax.grower_sheet import render_mix_sheet
from flahax.nutrient_acceptance import excused_rows, review_rows
from flahax.report_html import render_report

TANKS = {'A': 100.0, 'B': 100.0, 'acid': 10.0}
CUCUMBER = dict(
    water='ro',
    formula='Cucumber (Howard Resh)',
    ratio=100,
    ph=6.0,
    volume=10000.0,
    tank_litres=TANKS,
)


def row(symbol, ppm, assessment='requires_review', maximum=None):
    return {
        'symbol': symbol,
        'ppm': ppm,
        'target': None,
        'maximumPpm': maximum,
        'assessment': assessment,
    }


class AmountRuleTests(unittest.TestCase):
    AMOUNTS = {
        'Na': {'mgPerL': 5.0, 'basis': 'a trace amount'},
        'N_NH4': {'mgPerL': 14.0, 'basis': 'the allowance'},
    }

    def symbols(self, rows, water=None, amounts=AMOUNTS):
        return [r['symbol'] for r in review_rows(rows, water, amounts)]

    def test_without_amounts_every_row_needing_review_stays(self):
        rows = [row('Na', 2.0), row('N_NH4', 10.0)]
        self.assertEqual(self.symbols(rows, amounts=None), ['Na', 'N_NH4'])
        self.assertEqual(self.symbols(rows, amounts={}), ['Na', 'N_NH4'])

    def test_an_amount_the_products_add_up_to_the_stated_one_needs_no_maximum(self):
        rows = [row('Na', 5.0), row('N_NH4', 14.0)]
        self.assertEqual(self.symbols(rows), [])

    def test_an_amount_above_the_stated_one_still_needs_a_maximum(self):
        rows = [row('Na', 5.01), row('N_NH4', 14.01)]
        self.assertEqual(self.symbols(rows), ['Na', 'N_NH4'])

    def test_only_the_products_share_counts_when_the_water_holds_some(self):
        # sodium 40 mg/L in total, 36 from the water: the products add 4, under the amount
        rows = [row('Na', 40.0)]
        self.assertEqual(self.symbols(rows, water={'Na': 36.0}), [])
        self.assertEqual(self.symbols(rows, water={'Na': 30.0}), ['Na'])

    def test_a_nutrient_without_a_stated_amount_is_not_excused(self):
        self.assertEqual(self.symbols([row('Cl', 1.0)]), ['Cl'])

    def test_a_declared_maximum_is_never_affected(self):
        rows = [row('Na', 2.0, assessment='within_limit', maximum=3.0)]
        self.assertEqual(self.symbols(rows), [])
        self.assertEqual(excused_rows(rows, None, self.AMOUNTS), [])

    def test_the_excused_rows_carry_the_amount_that_excused_them(self):
        found = excused_rows([row('Na', 2.0), row('N_NH4', 20.0)], None, self.AMOUNTS)
        self.assertEqual([(r['symbol'], a['mgPerL']) for r, a in found], [('Na', 5.0)])


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.default = run_batch(BatchOptions(**CUCUMBER))
        cls.no_sodium = run_batch(BatchOptions(**CUCUMBER, trace_sodium_mg_per_l=0))
        cls.no_ammonium = run_batch(BatchOptions(**CUCUMBER, ammonium_allowance_percent=0))
        cls.neither = run_batch(
            BatchOptions(**CUCUMBER, trace_sodium_mg_per_l=0, ammonium_allowance_percent=0)
        )
        cls.declared = run_batch(BatchOptions(**CUCUMBER, limit=[('N_NH4', 15.0), ('Na', 5.0)]))

    def codes(self, summary):
        return [f['code'] for f in summary['matrix']['cells']['target_fit']['findings']]

    def message(self, summary):
        return ' '.join(f['message'] for f in summary['matrix']['cells']['target_fit']['findings'])

    def test_a_recipe_with_small_amounts_is_ready_without_a_typed_maximum(self):
        self.assertEqual(self.default['status'], 'ready')
        self.assertEqual(self.codes(self.default), [])
        self.assertEqual(self.default['formulation']['incidental_review'], [])

    def test_the_assumptions_that_were_used_are_recorded(self):
        assumed = {a['symbol']: a for a in self.default['assumed_limits']}
        self.assertEqual(sorted(assumed), ['N_NH4', 'Na'])
        self.assertAlmostEqual(assumed['Na']['amount_mg_per_l'], 5.0)
        self.assertAlmostEqual(assumed['N_NH4']['amount_mg_per_l'], 14.0, places=1)
        for symbol in assumed:
            self.assertGreater(assumed[symbol]['product_mg_per_l'], 0)
            self.assertLessEqual(
                assumed[symbol]['product_mg_per_l'], assumed[symbol]['amount_mg_per_l']
            )
            self.assertTrue(assumed[symbol]['basis'])

    def test_nothing_is_recorded_when_nothing_was_assumed(self):
        self.assertEqual(self.declared['assumed_limits'], [])
        self.assertEqual(self.neither['assumed_limits'], [])
        self.assertEqual(self.declared['status'], 'ready')

    def test_declining_sodium_brings_back_the_sodium_reason_only(self):
        self.assertEqual(self.no_sodium['status'], 'requires_review')
        self.assertIn('Na', self.message(self.no_sodium))
        self.assertNotIn('N_NH4', self.message(self.no_sodium))
        self.assertEqual([a['symbol'] for a in self.no_sodium['assumed_limits']], ['N_NH4'])

    def test_declining_ammonium_brings_back_the_ammonium_reason_only(self):
        self.assertEqual(self.no_ammonium['status'], 'requires_review')
        self.assertIn('N_NH4', self.message(self.no_ammonium))
        self.assertNotIn('Na ', self.message(self.no_ammonium))
        self.assertEqual([a['symbol'] for a in self.no_ammonium['assumed_limits']], ['Na'])

    def test_declining_both_is_todays_behaviour(self):
        self.assertEqual(self.neither['status'], 'requires_review')
        self.assertIn('N_NH4', self.message(self.neither))
        self.assertIn('Na', self.message(self.neither))

    def test_no_recipe_changes(self):
        def finals(summary):
            return {r['symbol']: r['final'] for r in summary['formulation']['rows']}

        self.assertEqual(finals(self.default), finals(self.neither))

    def test_the_assumptions_are_printed_on_every_output(self):
        lines = ' '.join(
            self.default['matrix']
            and __import__('flahax.result_wording', fromlist=['x']).matrix_lines(self.default)
        )
        self.assertEqual(len(re.findall(r'Assumed:', lines)), 2)
        sheet = ' '.join(re.sub(r'<[^>]+>', ' ', render_mix_sheet(self.default, depth=1)).split())
        report = ' '.join(re.sub(r'<[^>]+>', ' ', render_report(self.default)).split())
        for text in (sheet, report):
            self.assertIn('Assumed: sodium', text)
            self.assertIn('Assumed: ammonium', text)
        declared = ' '.join(
            re.sub(r'<[^>]+>', ' ', render_mix_sheet(self.declared, depth=1)).split()
        )
        self.assertNotIn('Assumed:', declared)


class AboveTheAmountTests(unittest.TestCase):
    def test_a_formula_whose_products_add_more_ammonium_asks_for_a_maximum(self):
        options = dict(
            water='ro',
            formula='Strawberry Drip Irrigation (schundler.com)',
            ratio=100,
            ph=6.0,
            volume=10000.0,
        )
        with_rule = run_batch(BatchOptions(**options))
        without = run_batch(BatchOptions(**options, ammonium_allowance_percent=0))
        message = ' '.join(
            f['message'] for f in with_rule['matrix']['cells']['target_fit']['findings']
        )
        self.assertEqual(with_rule['status'], 'requires_review')
        self.assertIn('N_NH4', message)
        self.assertEqual(
            {r['symbol']: r['final'] for r in with_rule['formulation']['rows']},
            {r['symbol']: r['final'] for r in without['formulation']['rows']},
        )


class InvalidAmountTests(unittest.TestCase):
    def codes(self, **option):
        with self.assertRaises(DeliveryError) as raised:
            run_batch(BatchOptions(**CUCUMBER, **option))
        return raised.exception.code, str(raised.exception)

    def test_an_amount_that_is_not_a_number_is_refused(self):
        for option in (
            dict(ammonium_allowance_percent='10'),
            dict(trace_sodium_mg_per_l=True),
            dict(trace_sodium_mg_per_l=float('nan')),
        ):
            code, message = self.codes(**option)
            self.assertEqual(code, 'invalid_value')
            self.assertIn('must be a number', message)

    def test_an_amount_out_of_range_is_refused(self):
        for option in (
            dict(ammonium_allowance_percent=-1),
            dict(ammonium_allowance_percent=100.5),
            dict(trace_sodium_mg_per_l=-0.1),
        ):
            code, message = self.codes(**option)
            self.assertEqual(code, 'invalid_value')
            self.assertIn('is out of range', message)


if __name__ == '__main__':
    unittest.main()
