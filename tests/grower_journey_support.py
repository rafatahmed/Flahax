# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the grower journey tests: the packaged-tomato batch and the
cross-check of the report, sheet and summary."""

import contextlib
import io
import json
import tempfile
from pathlib import Path

from flahax.batch_cli import main
from flahax.batch_request import BatchOptions, run_batch
from flahax.engine import load_library

NITRIC_65 = 'HNO3:0.65:1.39:Nitric acid 65%'


def tomato(**changes):
    options = dict(
        water='ro',
        formula='Tomato (Howard Resh)',
        acid=[NITRIC_65],
        tank_litres={'A': 100, 'B': 100, 'acid': 20},
        ratio=100,
        # these journeys are about the no-maximum path; the default amounts of ammonium and
        # sodium are covered by tests.test_acceptable_incidental
        ammonium_allowance_percent=0,
        trace_sodium_mg_per_l=0,
    )
    return run_batch(BatchOptions(**(options | changes)))


def check_grower_outputs(case, summary, report, sheet):
    """Check observable output contracts against the reported
    calculation quantities.
    """
    from html import unescape
    import math
    import re

    retired = (
        'identity_inconsistent',
        'ionic_strength_outside_phosphate_fit',
        'missing_evidence',
        'assumed_density_floor',
        'No salt combination meets every target',
        'exceeds the maximum imbalance',
    )
    for output in (json.dumps(summary), report, sheet):
        for message in retired:
            case.assertNotIn(message, output)
    case.assertIn(summary['ec']['status'], ('estimated', 'range'))
    low, high = summary['ec']['ec25_range_ms_cm']
    case.assertTrue(math.isfinite(low) and 0 < low <= high and math.isfinite(high))
    case.assertIn('EC', sheet)
    if summary['tanks']['required_tanks'] > 2:
        case.assertIn('needs a third tank', ' '.join(summary['warnings']))
    else:
        case.assertLessEqual(len(summary['tanks']['tanks']), 2)
    case.assertTrue(summary['formulation']['salts'])

    def cells(html):
        return [
            [
                unescape(re.sub('<[^>]+>', '', cell)).strip()
                for cell in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
            ]
            for row in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
        ]

    nutrient_table = re.search(r'<table><caption>Nutrient fit,.*?</table>', report, re.S)
    case.assertIsNotNone(nutrient_table)
    report_rows = {r[0]: r for r in cells(nutrient_table.group(0)) if len(r) == 4}
    sheet_text = unescape(re.sub('<[^>]+>', ' ', sheet))
    from flahax.result_wording import missed_rows

    outside = {r['symbol'] for r in missed_rows(summary)}  # misses outside the declared range
    misses = []
    for row in summary['formulation']['rows']:
        if row['target'] is None:
            continue
        symbol, target, actual = row['symbol'], row['target'], row['final']
        case.assertTrue(math.isfinite(actual), symbol)
        delta = actual - target
        tolerance = 1e-5 * target if target > 0 else 1e-6
        if target > 0:
            case.assertAlmostEqual(row['deltaPct'], 100 * delta / target, places=9)
        else:
            case.assertIsNone(row['deltaPct'])
        case.assertIn(symbol, report_rows)
        displayed = report_rows[symbol]
        case.assertAlmostEqual(float(displayed[1].replace(',', '')), target, delta=0.00051)
        case.assertAlmostEqual(float(displayed[2].replace(',', '')), actual, delta=0.00051)
        if abs(delta) > tolerance:
            misses.append(symbol)
        if symbol in outside:
            difference = re.search(r'([+-][0-9.eE+-]+) mg/L', displayed[3])
            case.assertIsNotNone(difference, (symbol, displayed))
            shown = float(difference.group(1))
            case.assertAlmostEqual(shown, delta, delta=abs(delta) * 0.00051)
            case.assertIn(difference.group(0), sheet_text)
    case.assertEqual(summary['formulation']['targets_met'], not misses)
    if outside:
        case.assertEqual(summary['status'], 'requires_review')
        case.assertIn('Review required', sheet)


class CatalogueFormulaChecks:
    """One real ``batch`` run per packaged formula."""

    def check_formula(self, formula):
        from flahax.requirement_fit import PH_TOLERANCE, met

        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(temp) / 'batch'
            code = main(
                [
                    '--formula',
                    formula,
                    '--water',
                    'ro',
                    '--volume',
                    '10000',
                    '--ratio',
                    '100',
                    '--ph',
                    '5.8',
                    '--acid',
                    NITRIC_65,
                    '--ammonium-allowance',
                    '0',
                    '--trace-sodium',
                    '0',
                    '--output',
                    str(out),
                ]
            )
            self.assertEqual(code, 0, formula)
            summary = json.loads((out / 'summary.json').read_text())
            check_grower_outputs(
                self,
                summary,
                (out / 'report.html').read_text(encoding='utf-8'),
                (out / 'batch-sheet.html').read_text(encoding='utf-8'),
            )
        # 10,000 L at 1:100 corresponds to 100 L of each stock tank.
        self.assertEqual(summary['tanks']['injection_ratio'], 100)
        self.assertEqual(summary['tanks']['temperature_c'], 20)
        self.assertEqual(summary['batch_litres'], 10000)
        ph = summary['ph']
        self.assertIsNotNone(ph['selected'], (formula, ph['message']))
        joint = ph['selected']['joint']
        self.assertIn(joint['reason'], ('residual_criteria_met', 'first_order_stationarity'))
        self.assertLessEqual(abs(joint['chargeResidual']), joint['chargeTolerance'])
        self.assertLessEqual(abs(joint['finalPh'] - ph['target_ph']), PH_TOLERANCE)
        self.assertLessEqual(joint['iterations'], 60)
        self.assertGreater(joint['evaluations'], 0)
        self.assertLess(joint['evaluations'], 10000, formula)
        if joint['reason'] == 'first_order_stationarity':
            self.assertLessEqual(joint['stationarityResidual'], 1e-6)
        rows = summary['formulation']['rows']
        if formula == 'Strawberry Drip Irrigation (schundler.com)':
            # D1: no ammonium maximum is applied by default, so the NH4-N
            # the fit brings (91.5 mg/L here) is shown and sent for review.
            ammonium = next(r for r in rows if r['symbol'] == 'N_NH4')
            self.assertIsNone(ammonium['target'])
            self.assertGreater(ammonium['final'], 8.0)
            self.assertIn('N_NH4', summary['formulation']['incidental_review'])
            self.assertIsNone(summary['formulation']['ammonium_allowance'])
        targets_met = all(met(r['target'], r['final']) for r in rows if r['target'] is not None)
        self.assertEqual(summary['formulation']['targets_met'], targets_met)
        if not targets_met:
            self.assertEqual(summary['status'], 'requires_review')


CATALOGUE_PARTS = 4


def install_formula_tests(case_class, part):
    """Add one test per packaged formula in ``part`` (numbered from 1) of the catalogue.

    Formula ``i`` belongs to part ``i % CATALOGUE_PARTS + 1``, so a formula added later joins a
    part without any module changing. The catalogue is checked in four modules so that each stays
    near two minutes.
    """

    def install(index, name):
        def test(self):
            self.check_formula(name)

        slug = ''.join(char.lower() if char.isalnum() else '_' for char in name).strip('_')
        test.__doc__ = f'Real batch contract for {name}.'
        setattr(case_class, f'test_formula_{index:02d}_{slug}', test)

    for index, formula in enumerate(load_library()['formulas']):
        if index % CATALOGUE_PARTS + 1 == part:
            install(index, formula['name'])
