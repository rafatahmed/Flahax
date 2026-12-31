# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Stock solubility from measured data: catalogue value first,
historical table second.
"""

import unittest

from flahax import group_tanks, render_batch_sheet, render_report, summarize_batch
from flahax.delivery_contracts import DeliveryError
from flahax.stock_solubility import (
    NO_DATA,
    SINGLE_SALT,
    SOLUTION_BASIS,
    SolubilityRow,
    check_stock_solubility,
    exceeds_message,
    kh2po4_reference,
    load_solubility_table,
)
from tests.grower_outputs_support import PACKAGED, PACKAGED_PRODUCTS, workflow

BY_NAME = {p['name']: p for p in PACKAGED_PRODUCTS}
VOLUME_UNSPECIFIED = 'g/L (volume basis unspecified by source)'


def packaged_rows(*pairs):
    return [dict(id=BY_NAME[n]['id'], name=n, gramsPerLitre=g) for n, g in pairs]


def check(name, dose, *, ratio=100, temperature=25, **kwargs):
    grouping = group_tanks(packaged_rows((name, dose)), PACKAGED_PRODUCTS)
    kwargs.setdefault('products', PACKAGED_PRODUCTS)
    [row] = check_stock_solubility(grouping.tanks, ratio, temperature, **kwargs)
    return row


def own_record(**water_solubility):
    return dict(
        BY_NAME['Potassium Nitrate'], physicalProperties=dict(waterSolubility=water_solubility)
    )


class CatalogueValueTests(unittest.TestCase):
    """The packaged catalogue's measured values, in their own basis
    (G16-G18).
    """

    def test_edta_chelates_retain_their_20c_values_at_a_25c_tank(self):
        for name, limit in (('Mn EDTA', 400), ('Iron EDTA', 45)):
            with self.subTest(product=name):
                row = check(name, 0.3)  # 30 g/L of stock
                self.assertIsInstance(row, SolubilityRow)
                self.assertEqual((row.status, row.limit_g_per_l), ('not_comparable', limit))
                self.assertAlmostEqual(row.stock_g_per_l, 30.0)
                self.assertEqual(row.basis, VOLUME_UNSPECIFIED)
                self.assertEqual((row.source_temperature_c, row.tank_temperature_c), (20, 25))
                self.assertIn('Flaha Agri Tech', row.source)

    def test_potassium_nitrate_uses_the_water_basis_and_says_so(self):
        row = check('Potassium Nitrate', 1.0)
        self.assertEqual((row.status, row.limit_g_per_l), ('not_comparable', 316))
        self.assertEqual(row.basis, 'g product/L water')

    def test_a_stock_above_the_value_exceeds(self):
        own = own_record(value=316, unit='g/L', basis='g product/L solution', temperatureC=20)
        row = check('Potassium Nitrate', 3.2, products=[own])
        self.assertEqual((row.status, row.reason), ('exceeds', 'above_single_product_limit'))
        message = exceeds_message(row, 25)
        for text in ('320', '316', 'g product/L solution', '20 °C source', 'tank at 25 °C'):
            self.assertIn(text, message)
        self.assertIn('mixture solubility is not established', message)

    def test_a_source_without_temperature_or_basis_keeps_the_raw_limit(self):
        row = check('Micro Combi Mix 2', 0.3)
        self.assertEqual((row.status, row.limit_g_per_l), ('not_comparable', 45))
        self.assertIsNone(row.source_temperature_c)
        row = check('Micro Combi Mix 2', 0.6)
        self.assertEqual(row.status, 'not_comparable')
        self.assertIn('temperature', row.qualification['unverified'])
        with self.assertRaises(DeliveryError):
            exceeds_message(row, 25)

    def test_a_product_with_no_data_is_not_checked_never_ok(self):
        row = check('Iron DTPA', 0.2)
        self.assertEqual((row.status, row.limit_g_per_l, row.source), ('not_checked', None, None))
        self.assertEqual(row.reason, NO_DATA)

    def test_the_catalogue_value_wins_over_the_historical_table(self):
        table = [dict(product='Potassium Nitrate', points=[[20, 100]], source='table')]
        row = check('Potassium Nitrate', 2.0, table=table)  # 200 g/L
        self.assertEqual((row.status, row.limit_g_per_l), ('not_comparable', 316))

    def test_grades_do_not_select_a_value(self):
        row = check('Potassium Nitrate', 1.0, product_grades={'Potassium Nitrate': 'G1'})
        self.assertEqual(row.limit_g_per_l, 316)
        self.assertEqual(row.qualification, check('Potassium Nitrate', 1.0).qualification)
        self.assertEqual(row.qualification['scope'], 'single_product')
        with self.assertRaises(DeliveryError):
            check('Potassium Nitrate', 1.0, product_grades=['G1'])


class ConversionAndFallbackTests(unittest.TestCase):
    def test_an_unknown_unit_is_not_checked_and_says_why(self):
        own = own_record(value=36, unit='g/100 g water', basis='g/100 g water', temperatureC=20)
        row = check('Potassium Nitrate', 1.0, products=[own], table=[])
        self.assertEqual(row.status, 'not_checked')
        self.assertTrue(row.reason.startswith(NO_DATA))
        self.assertIn('unsupported solubility unit', row.reason)

    def test_unusable_catalogue_values_fall_back_to_the_table_then_to_none(self):
        for bad in (
            dict(value=float('inf'), unit='g/L', basis='g product/L water', temperatureC=20),
            dict(value=-1, unit='g/L', basis='g product/L water', temperatureC=20),
            dict(value=True, unit='g/L', basis='g product/L water', temperatureC=20),
            dict(value=5, unit='mol/L', basis='x', temperatureC=20),
        ):
            with self.subTest(bad=bad):
                row = check('Potassium Nitrate', 1.0, products=[own_record(**bad)], table=[])
                self.assertEqual(row.status, 'not_checked')
                table = [dict(product='Potassium Nitrate', points=[[25, 200]], source='table')]
                row = check('Potassium Nitrate', 1.0, products=[own_record(**bad)], table=table)
                self.assertEqual((row.status, row.limit_g_per_l), ('ok', 200))

    def test_the_table_uses_the_nearest_point_without_interpolation(self):
        table = [dict(product='Potassium Nitrate', points=[[10, 90], [20, 110]], source='table')]
        for temperature, limit in ((14, 90), (15, 90), (16, 110), (35, 110), (0, 90)):
            with self.subTest(temperature=temperature):
                row = check(
                    'Potassium Nitrate', 1.0, temperature=temperature, products=None, table=table
                )
                self.assertEqual(row.limit_g_per_l, limit)
                self.assertEqual(row.basis, SOLUTION_BASIS)
                self.assertEqual(row.source, 'table')
                self.assertEqual(row.tank_temperature_c, temperature)

    def test_the_historical_table_is_unchanged_data(self):
        table = load_solubility_table()
        self.assertEqual(len(table), 20)
        self.assertTrue(all(set(r) <= {'product', 'points', 'source', 'notes'} for r in table))
        self.assertEqual(load_solubility_table('no/such/solubility.json'), [])


class PotassiumPhosphateReferenceTests(unittest.TestCase):
    name = 'Potassium Monobasic Phosphate'

    def test_iupac_sds_31_page_215_per_litre_of_saturated_solution(self):
        # One litre weighs 1147 g. The compiler reports 19.90 g per 100 g solution.
        from fractions import Fraction
        from math import inf, nextafter

        limit = float(Fraction(1147 * 1990, 10000))
        for stock, relation in (
            (210, 'below'),
            (nextafter(limit, -inf), 'below'),
            (limit, 'equal'),
            (nextafter(limit, inf), 'above'),
        ):
            row = check(self.name, stock, ratio=1)
            ref = row.qualification['pure_kh2po4']
            self.assertEqual(ref['relation'], relation)
            self.assertEqual(ref['solution_limit_g_per_l'], limit)
            self.assertEqual(ref['mass_percent'], 19.90)
            self.assertEqual(ref['solution_density_g_per_ml'], 1.147)
            self.assertEqual(ref['temperature_c'], 25)
            self.assertIn('215', ref['source'])
            self.assertEqual((row.limit_g_per_l, row.source_temperature_c), (226, 20))
            self.assertEqual(row.basis, 'g product/L water')
            self.assertEqual(row.status, 'not_comparable')
            self.assertIsNone(row.qualification['solution_limit_g_per_l'])
            self.assertFalse(row.qualification['verified'])
            self.assertFalse(row.mixture_approved)

    def test_pure_salt_api_rejects_invalid_inputs_and_never_transfers_density(self):
        for bad in (True, None, '25', float('nan'), float('inf')):
            with self.assertRaises(DeliveryError):
                kh2po4_reference(bad, 25)
            with self.assertRaises(DeliveryError):
                kh2po4_reference(210, bad)
        with self.assertRaises(DeliveryError):
            kh2po4_reference(-1, 20)
        self.assertIsNone(kh2po4_reference(210, 20))
        self.assertEqual(kh2po4_reference(0, 25)['relation'], 'below')

    def test_batch_stock_temperature(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from flahax.batch_cli import main

        with (
            TemporaryDirectory() as folder,
            redirect_stderr(StringIO()),
            redirect_stdout(StringIO()),
        ):
            out = Path(folder) / 'batch'
            args = [
                '--formula',
                'Tomato (Howard Resh)',
                '--water',
                'ro',
                '--output',
                str(out),
                '--quiet',
                '--stock-temperature-c',
            ]
            for value in ('nan', 'inf', '-1', '60.01'):
                with self.assertRaises(SystemExit) as error:
                    main([*args, value])
                self.assertEqual(error.exception.code, 2)
            self.assertFalse(out.exists())
            self.assertEqual(main([*args, '25']), 0)
            result = json.loads((out / 'summary.json').read_text(encoding='utf8'))
            row = next(r for r in result['solubility'] if r['product'] == self.name)
            self.assertEqual(row['tank_temperature_c'], 25)
            self.assertEqual(row['qualification']['pure_kh2po4']['relation'], 'below')

    def test_reference_requires_matching_temperature_and_identity(self):
        for temp in (20, 24.999999, 25.000001, 50):
            row = check(self.name, 2.1, temperature=temp)
            self.assertNotIn('pure_kh2po4', row.qualification)
        original = BY_NAME[self.name]
        for changes in (dict(id=None), dict(formula='K2HPO4'), dict(identityId=None)):
            row = check(self.name, 2.1, products=[dict(original, **changes)])
            self.assertNotIn('pure_kh2po4', row.qualification)
        for name in ('Potassium Nitrate', 'Ammonium Monobasic Phosphate'):
            self.assertNotIn('pure_kh2po4', check(name, 2.1).qualification)

    def test_commercial_limit_still_controls_even_when_pure_reference_disagrees(self):
        own = dict(
            BY_NAME[self.name],
            physicalProperties=dict(
                waterSolubility=dict(
                    value=200, unit='g/L', basis='g product/L solution', temperatureC=25
                )
            ),
        )
        row = check(self.name, 2.1, products=[own])
        self.assertEqual(row.qualification['pure_kh2po4']['relation'], 'below')
        self.assertEqual(row.status, 'exceeds')
        self.assertEqual(row.qualification['solution_limit_g_per_l'], 200)


class BatchSolubilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flow = workflow('Tomato (Howard Resh)', library=PACKAGED)

    def summary(self, ratio=100, temperature=25):
        return summarize_batch(
            self.flow,
            PACKAGED_PRODUCTS,
            title='Tomato',
            water_label='RO',
            injection_ratio=ratio,
            temperature_c=temperature,
        )

    def test_pure_reference_is_visible_without_changing_preparation(self):
        import json

        from flahax.result_wording import qualification_lines

        summary = json.loads(json.dumps(self.summary()))
        row = next(
            r for r in summary['solubility'] if r['product'] == 'Potassium Monobasic Phosphate'
        )
        self.assertEqual(row['qualification']['pure_kh2po4']['relation'], 'below')
        self.assertEqual(row['status'], 'not_comparable')
        self.assertEqual(summary['matrix']['preparation']['state'], 'not_verified')
        for page in (
            render_batch_sheet(summary),
            render_report(summary),
            ' '.join(qualification_lines(summary)),
        ):
            self.assertIn('below the pure KH2PO4 reference', page)
            self.assertIn('228.253 g/L solution', page)
        for stock, expected in ((228.253, 'equal to'), (230, 'above')):
            trial = dict(
                row,
                qualification=check(row['product'], stock, ratio=1).qualification,
                stock_g_per_l=stock,
            )
            lines = qualification_lines(dict(summary, solubility=[trial]))
            self.assertIn(f'{expected} the pure KH2PO4 reference', ' '.join(lines))
        del row['qualification']['pure_kh2po4']
        self.assertNotIn('pure KH2PO4', ' '.join(qualification_lines(summary)))

    def test_rows_carry_basis_temperatures_and_the_single_product_note(self):
        summary = self.summary()
        self.assertTrue(summary['solubility'])
        for row in summary['solubility']:
            self.assertEqual(row['note'], SINGLE_SALT)
            self.assertIn(row['status'], {'ok', 'exceeds', 'not_checked', 'not_comparable'})
            self.assertEqual(row['tank_temperature_c'], 25)
            self.assertFalse(row['mixture_approved'])
        self.assertEqual(SINGLE_SALT, 'single-product check; the mixed tank is not assessed')

    def test_a_stock_far_above_a_value_does_not_fit_with_the_exceedance_stated(self):
        summary = self.summary(ratio=2000)
        # Equipment never blocks the recipe: a preparation finding.
        self.assertEqual(summary['status'], 'requires_review')
        self.assertEqual(summary['matrix']['preparation']['state'], 'does_not_fit')
        self.assertIn(
            'stock_exceeds_solubility',
            [f['code'] for f in summary['matrix']['preparation']['findings']],
        )
        self.assertTrue(
            any('exceeds the recorded single-product limit' in w for w in summary['warnings'])
        )
        self.assertTrue(any(r['status'] == 'exceeds' for r in summary['solubility']))

    def test_unchecked_products_are_listed_on_the_sheet_and_the_report(self):
        summary = self.summary()
        missing = {r['product'] for r in summary['solubility'] if r['status'] == 'not_checked'}
        sheet, report = render_batch_sheet(summary), render_report(summary)
        if missing:
            self.assertIn('Solubility not checked (no solubility data)', sheet)
            for name in missing:
                self.assertIn(name, sheet.split('Solubility not checked', 1)[1])
        for page in (sheet, report):
            self.assertNotIn('conditional', page)
            self.assertNotIn('screening', page.lower().replace('precipitation screen', ''))
        self.assertIn('single-product limit', report)
        self.assertIn('°C source', report)


if __name__ == '__main__':
    unittest.main()
