# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Tests for flahax.grower_sheet."""

import copy
from html.parser import HTMLParser
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from flahax import load_library
from flahax.batch_request import BatchOptions, run_batch
from flahax.report_format import dose_number, grams
from flahax.report_html import render_batch_sheet, render_report
from flahax.canonical_result import seal_summary
from flahax.mix_results import _nutrient_rows
from flahax.status_matrix import assemble, finding
from flahax.grower_sheet import _reagent_card, agronomist_rows, render_mix_sheet
from tests.test_growers_page import WELL

NITRIC = ['HNO3:0.60:1.37:Nitric acid 60%']
TANKS = {'A': 20, 'B': 20, 'acid': 20}


def blocked_copy(summary):
    """The summary as a recipe blocked by a declared maximum, sealed again."""
    changed = copy.deepcopy(summary)
    changed.pop('export_identity', None)
    changed['matrix'] = assemble(
        [finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'Na is over its maximum')]
    )
    changed['status'] = 'blocked'
    return seal_summary(changed)


def tomato_ro():
    return run_batch(
        BatchOptions(
            water='ro',
            formula='Tomato (Howard Resh)',
            acid=NITRIC,
            tank_litres=TANKS,
            limit=[('N_NH4', 14)],
            ratio=500,  # potassium sulfate above its solubility value blocks the batch
        )
    )


class SheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The recorded recipes predate Calmag (added 2026-11-28), so it is left out.
        library = load_library()
        library['salts'] = [s for s in library['salts'] if s['name'] != 'Calmag']
        patch = mock.patch('flahax.batch_request.load_library', lambda: copy.deepcopy(library))
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.ro = tomato_ro()
        cls.ro_blocked = blocked_copy(cls.ro)
        cls.tmp = tempfile.TemporaryDirectory()
        well = Path(cls.tmp.name) / 'well.json'
        well.write_text(json.dumps(WELL), encoding='utf-8')
        cls.well = run_batch(
            BatchOptions(
                water=str(well),
                formula='Tomato (Howard Resh)',
                water_share=8,
                acid=NITRIC,
                limit=[('Na', 68.97), ('Cl', 106.35), ('N_NH4', 14)],
                volume=1000,
            )
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_sheet_lists_diagnostic_quantities_when_the_preparation_does_not_fit(self):
        a = next(t for t in self.ro['tanks']['tanks'] if t['name'] == 'A')
        calcium = next(p for p in a['products'] if p['name'] == 'Calcium Nitrate (ag grade)')
        recipe = next(p for p in self.ro['formulation']['salts'] if p['name'] == calcium['name'])
        self.assertAlmostEqual(
            calcium['gramsPerBatch'],
            recipe['gramsPerLitre'] * self.ro['batch_litres'],
            places=10,
        )
        sheet = render_mix_sheet(self.ro, 1)
        # Ratio 500 puts potassium sulfate above its solubility: the recipe is not blocked, but
        # the stock cannot be made, so the quantities are diagnostic and carry no tick boxes.
        self.assertEqual(self.ro['status'], 'ready')
        self.assertEqual(self.ro['matrix']['preparation']['state'], 'does_not_fit')
        self.assertIn('Preparation: does not fit', sheet)
        self.assertIn('not to be prepared (preparation does not fit your equipment)', sheet)
        self.assertNotIn('class="tick"', sheet)
        self.assertIn(grams(calcium['gramsPerBatch']), sheet)
        self.assertIn('Never add acid to tank A.', sheet)

    def test_blocked_reagent_is_not_a_preparation_instruction(self):
        sheet = render_mix_sheet(self.ro_blocked, 1)
        self.assertNotIn('Acid container:', sheet)
        self.assertNotIn('on its own injector.</p>', sheet)
        self.assertIn('Not usable as planned.', sheet)

    def test_agronomist_table_station_104(self):
        rows = {r['nutrient']: r for r in agronomist_rows(self.well)}
        ca = rows['Ca']
        self.assertEqual(ca['target'], 180)
        self.assertAlmostEqual(ca['water'], 19.52, places=2)
        self.assertAlmostEqual(ca['required'], 160.48, places=2)
        reported = next(r for r in self.well['formulation']['rows'] if r['symbol'] == 'Ca')
        self.assertEqual(ca['final'], reported['final'])
        self.assertEqual(ca['diff_mg_l'], reported['final'] - 180)
        self.assertEqual(ca['diff_pct'], 100 * (reported['final'] - 180) / 180)
        self.assertAlmostEqual(ca['achieved'], ca['final'] - ca['water'], places=12)
        self.assertIsNone(rows['Na']['target'])
        listed = [r['target'] is None for r in agronomist_rows(self.well)]
        self.assertEqual(listed, sorted(listed))  # formula nutrients first, then the others

    def test_depth_one_has_no_nutrient_table(self):
        self.assertNotIn('Nutrients, mg/L', render_mix_sheet(self.ro, 1))
        two = render_mix_sheet(self.ro, 2)
        self.assertIn('Nutrients, mg/L', two)
        self.assertIn(
            'Calcium Nitrate (ag grade), not in formula', two
        )  # untargeted ammonium names its source
        self.assertIn('after fertilizers', two)

    def test_report_preserves_condition_qualified_rules(self):
        # The visible report, not the embedded calculation evidence, which also carries
        # the saved inputs and so every catalogue note.
        report = render_report(self.ro).split('<pre id="flahax-result-data">')[0]
        self.assertNotIn('decision 2026-10-22', report)
        self.assertFalse(self.ro['tanks']['waived'])
        self.assertIn('Pairs kept apart', report)

    def test_blocked_sheet_offers_nothing_to_weigh(self):
        sheet = render_mix_sheet(self.ro_blocked, 1)
        self.assertIn('Not usable as planned.', sheet)
        self.assertNotIn('class="tick"', sheet)
        self.assertNotIn('Acid container', sheet)

    def test_zero_target_and_undefined_percentage_in_all_views(self):
        for final in (0, 1):
            summary = copy.deepcopy(self.ro)
            summary.pop('export_identity', None)
            summary.pop('calculation_identity', None)
            row = next(r for r in summary['formulation']['rows'] if r['symbol'] == 'K')
            row.update(target=0, final=final, deltaPct=None)
            summary['formulation']['unmet'] = [dict(row, reason='hard_zero')] if final else []
            summary = seal_summary(summary)
            actual = next(r for r in agronomist_rows(summary) if r['nutrient'] == 'K')
            self.assertEqual(actual['target'], 0)
            self.assertEqual(actual['diff_mg_l'], final)
            self.assertIsNone(actual['diff_pct'])
            self.assertIn('undefined (zero target)', render_report(summary))
            self.assertIn('undefined (zero target)', render_mix_sheet(summary, 2))
            self.assertIn('undefined (zero target)', str(_nutrient_rows(summary)))

    def test_offline_evidence_roundtrips_with_escaped_text_and_range_ec(self):
        summary = copy.deepcopy(self.ro_blocked)
        summary.pop('export_identity', None)
        summary.pop('calculation_identity', None)
        summary['title'] = '</pre><script>alert("x")</script>'
        summary['ec'].update(
            status='range',
            known_species_subtotal_ms_cm=0.123456789012345,
            ec25_ms_cm=None,
            ec25_range_ms_cm=(0.123456789012345, 0.3),
        )
        summary = seal_summary(summary)
        for render in (
            render_report,
            render_batch_sheet,
            lambda s: render_mix_sheet(s, 1),
            lambda s: render_mix_sheet(s, 2),
            lambda s: render_mix_sheet(s, 3),
        ):
            page = render(summary)
            parsed = EvidenceParser()
            parsed.feed(page)
            self.assertEqual(json.loads(''.join(parsed.payload)), json.loads(json.dumps(summary)))
            self.assertFalse(parsed.active)
            self.assertIn('Reported EC range: 0.12 to 0.30 mS/cm', page)
            self.assertNotIn('midpoint', page.lower())
            self.assertIn('EC uncertainty components', page)
            self.assertIn('physical validation is not established', page)
            self.assertNotIn('Direct batch: dissolve', page)
            self.assertNotIn('class="tick"', page)

    def test_blocked_selected_reagent_remains_diagnostic(self):
        summary = copy.deepcopy(self.ro_blocked)
        summary.pop('export_identity', None)
        summary.pop('calculation_identity', None)
        summary['ph']['selected'] = dict(
            direction='acid',
            product='Synthetic reagent',
            formula='HNO3',
            volume_ml_per_batch=0.001,
            mass_g_per_batch=0.002,
        )
        from flahax.result_wording import reagent_line

        self.assertIn('diagnostic only', reagent_line(summary))
        self.assertNotIn('Add ', reagent_line(summary))

    def test_positive_doses_do_not_disappear(self):
        for value in (1e-15, 0.00001, 0.01, 1, 1000):
            self.assertGreater(float(dose_number(value, 1).replace(',', '')), 0)


class UndeclaredMaximumTests(unittest.TestCase):
    """With no maximum entered, depths 2 and 3 say whether the assumed
    amounts in the status box apply (#542).
    """

    ASSUMED = 'No maximum concentrations declared; only the assumed amounts listed above apply.'
    NONE = 'No maximum concentrations declared; none are assumed.'

    def summary(self, **allowances):
        return run_batch(
            BatchOptions(
                water='ro', formula='Tomato (Howard Resh)', tank_litres=TANKS, **allowances
            )
        )

    def test_the_assumed_amounts_listed_above_apply(self):
        summary = self.summary()
        self.assertEqual(summary['limits'], [])
        self.assertTrue(summary['assumed_limits'])
        for depth in (2, 3):
            sheet = render_mix_sheet(summary, depth)
            self.assertIn('Assumed: ', sheet)
            self.assertLess(sheet.index('Assumed: '), sheet.index(self.ASSUMED))
            self.assertNotIn('none are assumed', sheet)
        self.assertNotIn(self.ASSUMED, render_mix_sheet(summary, 1))

    def test_none_are_assumed_only_without_assumed_amounts(self):
        summary = self.summary(ammonium_allowance_percent=0, trace_sodium_mg_per_l=0)
        self.assertEqual(summary['limits'], [])
        self.assertFalse(summary.get('assumed_limits'))
        for depth in (2, 3):
            sheet = render_mix_sheet(summary, depth)
            self.assertIn(self.NONE, sheet)
            self.assertNotIn('Assumed: ', sheet)


class OversizeReagentCardTests(unittest.TestCase):
    def test_a_dose_larger_than_the_reagent_stock_is_refused_on_the_card(self):
        volumes = {'prepared_litres': {'A': 100, 'acid': 100}}
        chosen = {'volume_ml_per_batch': 100001, 'direction': 'acid', 'product': 'Nitric acid'}
        summary = {
            'status': 'ready',
            'batch_litres': 10000,
            'ph': {'selected': chosen, 'direction': 'acid'},
            'volumes': volumes,
            'tanks': {'injection_ratio': 100},
        }
        card = _reagent_card(summary, volumes)
        self.assertIn('card warn', card)
        self.assertIn('Do not prepare this stock', card)
        self.assertNotIn('<b>Nitric acid</b>', card)


class QualificationTests(unittest.TestCase):
    def test_missing_and_zero_doses_remain_distinct(self):
        self.assertEqual(dose_number(None), 'Not available')
        self.assertEqual(dose_number(0), '0')
        self.assertEqual(dose_number(-1), '-1')

    def test_ec_applicability_states_and_real_range_only(self):
        from flahax.result_wording import qualification_lines

        self.assertIn('not evaluated', ' '.join(qualification_lines({'ec': None})))
        estimated = dict(
            status='estimated',
            ec25_ms_cm=0,
            ec25_range_ms_cm=(0, 0),
            uncertainty_components={'model': {'status': 'not_validated'}},
        )
        lines = ' '.join(qualification_lines({'ec': estimated}))
        self.assertIn('calculated estimate: 0 mS/cm', lines)
        self.assertNotIn('Reported EC range', lines)  # one value is not a range
        self.assertIn('model not validated', lines)
        bare = dict(status='estimated', ec25_ms_cm=1, ec25_range_ms_cm=(1, 1))
        self.assertIn(
            'EC uncertainty components: not reported',
            ' '.join(qualification_lines({'ec': bare})),
        )
        ranged = dict(estimated, status='range', ec25_ms_cm=None, ec25_range_ms_cm=(0, 0.2))
        lines = ' '.join(qualification_lines({'ec': ranged}))
        self.assertIn('Reported EC range: 0.00 to 0.20 mS/cm.', lines)
        self.assertNotIn('calculated estimate', lines)
        self.assertNotIn('midpoint', lines.lower())
        ranged['status'] = 'not_supported'
        lines = ' '.join(qualification_lines({'ec': ranged}))
        self.assertNotIn('calculated estimate', lines)
        self.assertNotIn('Reported EC range', lines)

    def test_independent_nutrient_arithmetic_and_incidental_distinction(self):
        # Independent fixture: 2 mg/L water + 3 fertilizer + 4 reagent =
        # 9 final.
        summary = {
            'water': {'analysis_mg_per_litre': {'K': 2}},
            'formulation': {
                'rows': [
                    {'symbol': 'K', 'target': 10, 'final': 2 + 3 + 4},
                    {'symbol': 'Na', 'target': None, 'final': 1},
                    {'symbol': 'Cl', 'target': None, 'final': 0},
                    {'symbol': 'P', 'target': 0, 'final': 0},
                ]
            },
        }
        rows = {r['nutrient']: r for r in agronomist_rows(summary)}
        self.assertEqual(rows['K']['required'], 8)
        self.assertEqual(rows['K']['achieved'], 7)
        self.assertEqual(rows['K']['diff_mg_l'], -1)
        self.assertEqual(rows['K']['diff_pct'], -10)
        self.assertIsNone(rows['Na']['target'])
        self.assertNotIn('Cl', rows)
        self.assertEqual(rows['P']['target'], 0)


class EvidenceParser(HTMLParser):
    """Read the inert evidence element and reject active
    dependencies.
    """

    def __init__(self):
        super().__init__()
        self.inside = False
        self.payload = []
        self.active = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'pre' and attrs.get('id') == 'flahax-result-data':
            self.inside = True
        if tag in {'script', 'iframe', 'object'} or any(
            k in {'src', 'href'} or k.startswith('on') for k in attrs
        ):
            self.active.append((tag, attrs))

    def handle_endtag(self, tag):
        if tag == 'pre':
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.payload.append(data)


if __name__ == '__main__':
    unittest.main()
