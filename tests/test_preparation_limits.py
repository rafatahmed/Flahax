# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Preparation evidence must apply to the product and reference litre."""

import unittest
from copy import deepcopy

from flahax import VolumeLitres, load_library, plan_fertilizer_workflow, summarize_batch
from flahax.report_html import render_batch_sheet, render_report
from flahax.stock_solubility import check_stock_solubility
from flahax.tank_grouping import ConcentrateTank, TankProduct
from tests.test_stock_unsupported_temperature import DeliveryError, limits, plan, synthetic_model

DENSITIES = dict(solutionDensityGPerMl=1.04, waterDensityGPerMl=1.0)
WATER = 'g product/L water'


def product(pid='a', value=100, **fields):
    data = dict(value=value, unit='g/L', basis=WATER, temperatureC=20)
    return dict(id=pid, name='Salt', physicalProperties=dict(waterSolubility=data | fields))


def check(*products, temperature=20):
    tank = ConcentrateTank('A', (TankProduct('a', 'Salt', 0.98, 'x'),), True, ())
    (row,) = check_stock_solubility([tank], 100, temperature, products=products)
    return row


class PreparationTests(unittest.TestCase):
    def test_equivalent_references_have_the_same_outcome(self):
        water = check(product(**DENSITIES))
        solution = check(product(value=104000 / 1100, basis='g/L solution'))
        self.assertEqual(water.status, 'exceeds')
        self.assertEqual(solution.status, water.status)
        self.assertEqual(water.limit_g_per_l, 100)
        self.assertAlmostEqual(water.qualification['solution_limit_g_per_l'], 104000 / 1100)

    def test_water_requires_matching_temperature_and_both_densities(self):
        for fields in ({}, dict(solutionDensityGPerMl=1), dict(waterDensityGPerMl=1)):
            row = check(product(**fields))
            self.assertFalse(row.qualification['verified'])
            self.assertEqual(row.status, 'not_comparable')
        self.assertEqual(check(product(**DENSITIES), temperature=30).status, 'not_comparable')

    def test_id_controls_selection_even_with_identical_names(self):
        a = product(**DENSITIES)
        b = product('b', 200, **DENSITIES)
        for records in ([a, b], [b, a]):
            self.assertEqual(check(*records).status, 'exceeds')
        with self.assertRaises(DeliveryError):
            check(b)
        self.assertEqual(check(dict(a, id=None)).status, 'not_comparable')
        self.assertEqual(check(dict(a, name='Renamed salt')).status, 'exceeds')
        for records in ([a, a], [dict(a, id=None), dict(b, id=None)]):
            with self.assertRaises(DeliveryError):
                check(*records)

    def test_equal_limits_never_depend_on_record_order(self):
        a, b = limits()
        c = dict(a, id='other', basis=None)

        def run(x, y):
            return plan(20, limit_records=[x, y, b], model=synthetic_model)

        self.assertEqual(run(a, c), run(c, a))
        self.assertFalse(run(a, c).mixture_approved)
        d = dict(a, id='also-documented')
        self.assertEqual(run(a, d), run(d, a))
        self.assertTrue(run(d, a).mixture_approved)

    def test_compare_after_conversion_even_with_another_unknown_limit(self):
        a, b = limits()
        water = dict(
            a,
            id='water',
            maxGramsPerLitre=51,
            basis=WATER,
            **dict(DENSITIES, solutionDensityGPerMl=1),
        )
        for other in (a, dict(a, basis=None)):
            with self.assertRaises(DeliveryError) as caught:
                plan(20, limit_records=[other, water, b])
            self.assertEqual(caught.exception.code, 'solubility_exceeded')

    def test_normalize_before_selecting_and_preserve_the_source(self):
        a, b = limits(calcium_limit=97)
        water = dict(a, id='water', basis=WATER, maxGramsPerLitre=100, **DENSITIES)
        for records in ([a, water, b], [water, b, a]):
            result = plan(20, limit_records=records, model=synthetic_model)
            self.assertTrue(result.mixture_approved)
            self.assertIn('water', result.solubility_limit_ids)
            q = result.qualification[0]
            self.assertAlmostEqual(q['solution_limit_g_per_l'], 104000 / 1100)
            self.assertEqual(q['source_limit_g_per_l'], 100)
            self.assertEqual(q['unverified'], ['mixture'])

    def test_missing_conversion_blocks_approval_and_invalid_inputs_are_rejected(self):
        a, b = limits()
        water = dict(a, basis=WATER)
        result = plan(20, limit_records=[water, b], model=synthetic_model)
        self.assertFalse(result.mixture_approved)
        self.assertEqual(result.unverified[0]['aspect'], 'water_conversion')
        self.assertNotIn(a['id'], result.solubility_limit_ids)
        with self.assertRaises(DeliveryError):
            plan(20, limit_records=[a, water, b])
        for value in (0, True, -1, float('inf')):
            with self.assertRaises(DeliveryError):
                plan(20, limit_records=[dict(water, solutionDensityGPerMl=value), b])
            with self.assertRaises(DeliveryError):
                check(product(waterDensityGPerMl=value, solutionDensityGPerMl=1))

    def test_workflow_explains_missing_conversion(self):
        from flahax import InjectionRatio, StockTank, TemperatureCelsius
        from tests.test_water_workflow import products

        salt = products()[5]
        flow = plan_fertilizer_workflow(
            [salt],
            {'K': 10},
            {},
            6.5,
            final_volume=VolumeLitres(100),
            stocks=dict(
                injection_ratio=InjectionRatio(100),
                tanks=[StockTank('A', VolumeLitres(2))],
                compatibility_rules=[],
                solubility_limits=[dict(limits()[0], productId=salt['id'], basis=WATER)],
                temperature=TemperatureCelsius(20),
            ),
        )
        self.assertIn('water-to-solution conversion', flow.stages['stocks'].message)

    def test_batch_reports_and_quantities(self):
        iron = next(p for p in load_library()['salts'] if p['name'] == 'Iron EDTA')
        results = []
        for fields, expected in [({}, 'not_verified'), (DENSITIES, 'does_not_fit')]:
            salt = deepcopy(iron)
            salt.update(product(**fields))
            flow = plan_fertilizer_workflow(
                [salt], {'Fe': 127.4}, {}, 5.8, final_volume=VolumeLitres(1000)
            )
            r = summarize_batch(flow, [salt], title='T', water_label='RO', temperature_c=20)
            self.assertEqual(r['matrix']['preparation']['state'], expected)
            for render in (render_report, render_batch_sheet):
                self.assertIn('94.55 g/L solution' if fields else 'not comparable', render(r))
            results.append(r['formulation'])
        self.assertEqual(results[0], results[1])
