# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Interactive flahax mix: test_mix_cli_limits_and_notes."""

import contextlib
import io
import json
import shutil
from pathlib import Path
import unittest
from unittest import mock
from flahax.batch_cli import main as batch
from flahax.mix_store import Store
from tests.mix_cli_support import END, MixCliCase, NITRIC, RO, SPEC, TOMATO


class MixLimitsAndNotesTests(MixCliCase):
    def test_limits_are_never_assumed(self):
        code, _, _ = self.full()
        self.assertEqual(Store(self.home).load('sessions', 'tomato-howard-resh-ro')['limits'], {})
        shutil.rmtree(self.home)  # a fresh store, so the script below matches
        with mock.patch(
            'flahax.mix_cli.run_batch',
            wraps=__import__('flahax.batch_request').batch_request.run_batch,
        ) as run:
            code, lines, target = self.full(water_answers=['1', 'Na=69'], out='limited')
        self.assertIn(code, (0, 3), lines)
        self.assertEqual(run.call_args.args[0].limit, [('Na', 69.0)])
        summary = json.loads((target / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(
            [(r['symbol'], r['maximumPpm']) for r in summary['limits']], [('Na', 69.0)]
        )

    def test_added_products_keep_notes_and_run_through_batch(self):
        single = [
            '2',
            'iron ii sulfate',
            'Ferrous sulfate 97 %',
            'Example Supplier',
            '2026-01-15',
            'TDS-1',
            '',
            '',
            'use within a week',
        ]
        compound = [
            '3',
            'WS NPK 20-20-20 + TE',
            'Van Iperen International',
            '2025-03-28',
            'WS NPK sheet',
            '5',
            '3',
            '12',
            '20',
            '20',
            '',
            '',
            '',
            '0.056',
            '0.028',
            '0.008',
            '0.006',
            '0.01',
            '0.004',
            '',
            '',
            '1',
            'tank pH above 4; keep dry',
        ]
        target = Path(self.tmp.name) / 'out'
        code, lines, _ = self.run_mix(
            SPEC + RO + TOMATO + ['1'] + single + compound + ['1', ''] + NITRIC + END,
            '--output',
            str(target),
        )
        self.assertIn(code, (0, 3), lines)
        self.assertIn('Added Ferrous sulfate 97 % as Iron II Sulfate (Hepahydrate).', lines)
        store = Store(self.home).load('stores', 'my-fertilizers')
        graded = {p['name']: p for p in store if 'grade' in p}
        self.assertEqual(
            graded['Iron II Sulfate (Hepahydrate)']['grade']['compatibility_notes'],
            ['use within a week'],
        )
        self.assertEqual(
            graded['WS NPK 20-20-20 + TE']['grade']['compatibility_notes'],
            ['tank pH above 4', 'keep dry'],
        )
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = batch(
                [
                    '--crop',
                    'tomato (howard',
                    '--water',
                    'ro',
                    '--acid',
                    'HNO3:0.6:1.37',
                    '--products',
                    str(self.home / 'stores/my-fertilizers.json'),
                    '--output',
                    str(Path(self.tmp.name) / 'b'),
                ]
            )
        self.assertIn(code, (0, 3), err.getvalue())
        summary = json.loads((Path(self.tmp.name) / 'b/summary.json').read_text(encoding='utf-8'))
        self.assertNotEqual(
            summary['stages']['chemistry']['status'], 'blocked', summary['stages']['chemistry']
        )


if __name__ == '__main__':
    unittest.main()
