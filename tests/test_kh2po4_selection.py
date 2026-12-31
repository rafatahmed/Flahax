# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Decision tests for the KH2PO4 reference. All declarations are synthetic."""

from copy import deepcopy
import unittest

from flahax import (
    DeliveryError,
    InjectionRatio,
    StockTank,
    TemperatureCelsius,
    VolumeLitres,
    final_solution_recipe,
    plan_fertilizer_workflow,
    plan_stocks,
    summarize_batch,
)
from flahax.batch_summary import EquipmentCheck
from tests.test_stock_planning import record
from tests.test_stock_solubility import BY_NAME, check

NAME = 'Potassium Monobasic Phosphate'


def product():
    item = deepcopy(BY_NAME[NAME])
    item['physicalProperties']['kh2po4Equivalence'] = {
        'productId': item['id'],
        'pureKH2PO4': True,
        'source': 'Synthetic certificate A',
    }
    return item


def plan(item, stock, temperature=25, limits=(), products=None):
    recipe = final_solution_recipe(
        dict(feasible=True, salts=[dict(id=item['id'], name=item['name'], gramsPerLitre=stock)]),
        VolumeLitres(1),
    )
    return plan_stocks(
        recipe,
        InjectionRatio(1),
        [StockTank('A', VolumeLitres(1))],
        [],
        limits,
        TemperatureCelsius(temperature),
        products=[item] if products is None else products,
    )


class ReferenceSelectionTests(unittest.TestCase):
    def test_stock_api_validates_products_and_keeps_source_identity(self):
        item = product()
        for invalid in (
            42,
            '',
            [dict(item, id='other')],
            [
                dict(
                    item,
                    physicalProperties=dict(
                        waterSolubility=dict(value=190, unit='g/L'), source='unstructured'
                    ),
                )
            ],
        ):
            with self.assertRaises(DeliveryError):
                plan(item, 210, products=invalid)
        renamed = dict(item, name='MKP', id='reagent-lot')
        renamed['physicalProperties']['kh2po4Equivalence']['productId'] = 'reagent-lot'
        result = plan(renamed, 210, products={'reagent-lot': renamed})
        self.assertEqual(result.qualification[0]['equivalence_source'], 'Synthetic certificate A')

    def test_reference_controls_all_three_paths(self):
        for dose, status, preparation in ((0.21, 'ok', 'fits'), (0.23, 'exceeds', 'does_not_fit')):
            item = product()
            settings = dict(injection_ratio=1000, temperature_c=25, available_tanks=2)
            flow = plan_fertilizer_workflow(
                [item],
                dict(K=287 * dose, P=227 * dose),
                {},
                5.8,
                final_volume=VolumeLitres(1000),
                stocks=dict(
                    injection_ratio=InjectionRatio(1000),
                    tanks=[StockTank('A', VolumeLitres(2))],
                    compatibility_rules=[],
                    solubility_limits=[],
                    temperature=TemperatureCelsius(25),
                ),
            )
            batch = summarize_batch(flow, [item], title='MKP', water_label='RO', **settings)
            (row,) = batch['solubility']
            self.assertEqual(row['status'], status)
            self.assertEqual(row['limit_g_per_l'], 228.253)
            from flahax.result_wording import qualification_lines

            self.assertIn(
                'Equivalence declared by Synthetic certificate A',
                ' '.join(qualification_lines(batch)),
            )
            self.assertEqual(row['qualification']['catalogue_reference']['value'], 226)
            self.assertEqual(batch['matrix']['preparation']['state'], preparation)
            self.assertFalse(row['mixture_approved'])
            error = EquipmentCheck(
                [item], rules=[], tank_capacities_litres=None, batch_litres=1000, **settings
            )(flow)
            if status == 'ok':
                self.assertIsNone(error)
                self.assertEqual(
                    flow.stages['stocks'].value.solubility_limit_ids, ('iupac-sds31-p215',)
                )
                self.assertFalse(flow.stages['stocks'].value.mixture_approved)
            else:
                self.assertEqual(error['error_code'], 'solubility_exceeded')
                self.assertEqual(flow.stages['stocks'].error_code, 'solubility_exceeded')

    def test_at_limit_and_above_without_catalogue_water_value(self):
        item = product()
        del item['physicalProperties']['waterSolubility']
        for stock in (210, 228.253):
            row = check(NAME, stock, ratio=1, products=[item])
            self.assertEqual(row.status, 'ok')
            self.assertTrue(row.qualification['verified'])
            result = plan(item, stock)
            self.assertEqual(result.qualification[0]['solution_limit_g_per_l'], row.limit_g_per_l)
            self.assertFalse(result.mixture_approved)
        with self.assertRaises(DeliveryError) as caught:
            plan(item, 230)
        self.assertEqual(caught.exception.code, 'solubility_exceeded')

    def test_unknown_grade_and_historical_estimate_never_decide(self):
        item = deepcopy(BY_NAME[NAME])
        del item['physicalProperties']['waterSolubility']
        row = check(NAME, 210, ratio=1, products=[item])
        self.assertEqual(row.status, 'not_comparable')
        self.assertEqual(row.limit_g_per_l, 199.7)
        self.assertFalse(row.qualification['verified'])
        self.assertIsNone(row.qualification['solution_limit_g_per_l'])
        self.assertTrue(plan(item, 230).unverified)
        flow = plan_fertilizer_workflow(
            [item], dict(K=60.27, P=47.67), {}, 5.8, final_volume=VolumeLitres(1000)
        )
        summary = summarize_batch(
            flow, [item], title='MKP', water_label='RO', injection_ratio=1000, temperature_c=25
        )
        self.assertEqual(summary['matrix']['preparation']['state'], 'not_verified')
        self.assertTrue(any('assumed density' in w for w in summary['warnings']))

    def test_declaration_must_be_explicit_and_bound_to_the_material(self):
        for changes in (
            dict(productId='wrong'),
            dict(source=' '),
            dict(pureKH2PO4=1),
            dict(pureKH2PO4=False),
            dict(ignored=True),
        ):
            item = product()
            item['physicalProperties']['kh2po4Equivalence'].update(changes)
            with self.assertRaises(DeliveryError):
                check(NAME, 210, ratio=1, products=[item])
            with self.assertRaises(DeliveryError):
                plan(item, 210)
        for changes in (
            dict(formula='K2HPO4'),
            dict(identityId='other'),
            dict(physicalProperties='bad'),
        ):
            with self.assertRaises(DeliveryError):
                plan(dict(product(), **changes), 210)
        for records in ([product(), product()], [dict(id='')]):
            with self.assertRaises(DeliveryError):
                plan(product(), 210, products=records)

    def test_no_density_transfer_and_applicable_supplier_wins(self):
        item = product()
        for temp in (20, 24.999, 25.001):
            self.assertEqual(
                check(NAME, 230, ratio=1, products=[item], temperature=temp).status,
                'not_comparable',
            )
            self.assertTrue(plan(item, 230, temp).unverified)
        item['physicalProperties']['waterSolubility'] = dict(
            value=200, unit='g/L', basis='g product/L solution', temperatureC=25
        )
        self.assertEqual(check(NAME, 210, ratio=1, products=[item]).status, 'exceeds')
        with self.assertRaises(DeliveryError) as caught:
            plan(item, 210)
        self.assertEqual(caught.exception.code, 'solubility_exceeded')
        self.assertEqual(
            check(NAME, 210, ratio=1, products=[item], temperature=30).status, 'not_comparable'
        )
        self.assertTrue(plan(item, 210, 30).unverified)

    def test_unknown_supplier_temperature_cannot_qualify_a_stock(self):
        item = deepcopy(BY_NAME[NAME])
        del item['physicalProperties']['waterSolubility']['temperatureC']
        self.assertTrue(plan(item, 210).unverified)
        self.assertEqual(check(NAME, 210, ratio=1, products=[item]).status, 'not_comparable')

    def test_explicit_records_remain_enforceable_in_any_order(self):
        item = product()

        def cap(key, value):
            return record(
                key,
                productId=item['id'],
                maxGramsPerLitre=value,
                basis='g product/L solution',
                temperatureMinC=25,
                temperatureMaxC=25,
            )

        records = [cap('strict', 200), cap('loose', 300)]
        for limits in (records, records[::-1]):
            with self.assertRaises(DeliveryError) as caught:
                plan(item, 210, limits=limits)
            self.assertEqual(caught.exception.code, 'solubility_exceeded')
            self.assertEqual(plan(item, 190, limits=limits).solubility_limit_ids, ('strict',))
        with self.assertRaises(DeliveryError):
            plan(item, 230, limits=[records[1]])
        with self.assertRaises(DeliveryError):
            plan(item, 210, limits=[cap('iupac-sds31-p215', 300)])
        self.assertTrue(plan(item, 210, limits=[dict(records[0], basis='g/L')]).unverified)
