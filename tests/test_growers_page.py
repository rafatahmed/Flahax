# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The worked example in "A batch from files" (#80, was the growers
page) matches flahax batch.
"""

import contextlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest

from flahax.batch_cli import main as batch
from tests.catalogue_history import historical_catalogue

PAGE = Path(__file__).resolve().parents[1] / 'docs/site/agronomist/batch-command.md'
WELL = dict(
    id='station-104',
    measured_ph=7.8,
    mg_per_litre=dict(
        Ca=244, Mg=100.8, K=44.2, Na=680, Cl=1280.4, S=241.43, N_NO3=3.474, HCO3=196.9
    ),
)
ACID = 'HNO3:0.60:1.37:Nitric acid 60%'


def run(tmp, *argv):
    out = Path(tmp) / str(abs(hash(argv)))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = batch(
            [
                '--formula',
                'Tomato (Howard Resh)',
                '--limit',
                'N_NH4=14',
                *argv,
                '--output',
                str(out),
            ]
        )
    return code, json.loads((out / 'summary.json').read_text(encoding='utf-8'))


class GrowersPageTests(unittest.TestCase):
    # 33c5df2 catalogue: the page's Tomato (Howard Resh) runs on the
    # packaged catalogue leave search_incomplete rows and mix at pH
    # 4.89, below the 5.8 target, so the eight and nine percent cases it
    # documents do not arise.
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(historical_catalogue())
        cls.page = PAGE.read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            water = Path(tmp) / 'well.json'
            water.write_text(json.dumps(WELL), encoding='utf-8')
            limits = ('--acid', ACID, '--limit', 'Na=68.97', '--limit', 'Cl=106.35')
            cls.eight = run(tmp, '--water', str(water), '--water-share', '8', *limits)
            cls.nine = run(tmp, '--water', str(water), '--water-share', '9', *limits)
            cls.ro = run(tmp, '--water', 'ro', '--acid', ACID)
            cls.ro_no_acid = run(tmp, '--water', 'ro')

    def test_the_water_file_on_the_page_is_the_one_tested(self):
        block = re.search(r'```json\n(\{"id": "station-104".*?)```', self.page, re.S).group(1)
        self.assertEqual(json.loads(block), WELL)

    def test_historical_table_is_not_current_delivery_authorization(self):
        code, summary = self.eight
        self.assertEqual((code, summary['status']), (0, 'ready'))  # every check passes
        self.assertIn('Historical 0.6.0 figures', self.page)
        self.assertIn('not current mixing instructions', self.page)
        # The A/B layout: magnesium sulfate shares tank B with the
        # phosphate.
        self.assertEqual(len(summary['tanks']['tanks']), 2)
        tanks = {p['name']: t['name'] for t in summary['tanks']['tanks'] for p in t['products']}
        self.assertEqual(
            tanks['Magnesium Sulfate (Heptahydrate)'], tanks['Potassium Monobasic Phosphate']
        )

    def test_current_eight_percent_output_preserves_limits_and_selects_a_reagent(self):
        _, s = self.eight
        self.assertFalse(s['formulation']['unmet'])
        self.assertIsNotNone(s['ph']['selected'])
        self.assertNotEqual(s['ph']['status'], 'blocked')
        self.assertTrue(s['ph']['candidates'])
        self.assertFalse(any(c['status'] == 'rejected' for c in s['ph']['candidates']))
        limits = {row['symbol']: row['analyticalPpm'] for row in s['limits']}
        # Product chloride may add to the measured water, up to the
        # explicit cap.
        self.assertGreaterEqual(limits['Cl'], WELL['mg_per_litre']['Cl'] * 0.08)
        self.assertLessEqual(limits['Cl'], 106.35)
        self.assertLessEqual(limits['Na'], 68.97)
        self.assertLessEqual(limits['N_NH4'], 14)
        self.assertEqual(s['ec']['status'], 'range')
        self.assertIsNone(s['ec']['reason'])
        self.assertIsNone(s['ec']['ec25_ms_cm'])
        low, high = s['ec']['ec25_range_ms_cm']
        self.assertLess(low, high)

    def test_nine_percent_stays_blocked_by_chloride_and_ro_reports_the_missing_acid(self):
        code, nine = self.nine
        self.assertEqual((code, nine['status']), (3, 'blocked'))
        self.assertEqual(
            round(next(r['analyticalPpm'] for r in nine['limits'] if r['symbol'] == 'Cl'), 1),
            115.2,
        )
        self.assertIn('115.2 mg/L chloride', self.page)
        for (code, result), expected in (
            (self.ro, (0, 'requires_review')),
            # No acid was supplied: the pH plan cannot be made, a model-basis review.
            (self.ro_no_acid, (0, 'requires_review')),
        ):
            self.assertEqual((code, result['status']), expected)
            self.assertGreater(result['ph']['unadjusted_ph'], result['ph']['target_ph'])
        self.assertIsNotNone(self.ro[1]['ph']['selected'])
        self.assertIsNone(self.ro_no_acid[1]['ph']['selected'])  # no acid was supplied
