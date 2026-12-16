# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The result words say what is true about the acceptable range (#540): the
default range is not called declared, and with no range a miss is a miss.
"""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from flahax.batch_cli import main as batch

from tests.mix_cli_support import CATALOGUE, NITRIC, RO, SPEC, TOMATO as FORMULA, MixCliCase
from tests.test_entry_inputs import TOMATO, run

UNTRUE = ('declared range', 'ranges you declared')


def texts(folder):
    """Every file the run wrote, as text."""
    return {p.name: p.read_text(encoding='utf-8') for p in Path(folder).iterdir()}


class DefaultRangeWordingTests(MixCliCase):
    """#540: ``flahax mix`` applies the default range; nobody declared it."""

    def test_the_default_range_is_not_called_declared(self):
        code, lines, target = self.full()
        self.assertIn(code, (0, 3), lines)
        summary = json.loads((target / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['deviation_ranges']['percent'], 10.0)
        explanation = summary['status_explanations']['formulation']
        self.assertTrue(
            explanation.startswith('Nutrient targets are met within the acceptable range: '),
            explanation,
        )
        outputs = {'printed': '\n'.join(lines), **texts(target)}
        for name, content in outputs.items():
            for words in UNTRUE:
                self.assertFalse(words in content, f'{name}: {words}')

    def test_the_full_report_does_not_call_the_default_range_declared(self):
        target = Path(self.tmp.name) / 'full'
        code, lines, _ = self.run_mix(
            SPEC + RO + FORMULA + CATALOGUE + NITRIC + ['', '3', ''], '--output', str(target)
        )
        self.assertIn(code, (0, 3), lines)
        report = (target / 'report.html').read_text(encoding='utf-8')
        self.assertIn('Acceptable deviation ranges', report)
        for words in UNTRUE:
            self.assertFalse(words in report, words)


class NoRangeWordingTests(unittest.TestCase):
    """#540: with ``--range-percent 0`` no range applies, so a miss is a miss."""

    def test_without_a_range_the_misses_are_not_called_outside_a_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {'FLAHAX_HOME': str(Path(tmp) / 'home')}):
                code, printed = run(
                    batch,
                    [
                        *TOMATO,
                        '--water',
                        'ro',
                        '--range-percent',
                        '0',
                        '--output',
                        str(Path(tmp) / 'out'),
                    ],
                )
            self.assertIn(code, (0, 3), printed)
            outputs = {'printed': printed, **texts(Path(tmp) / 'out')}
        summary = json.loads(outputs['summary.json'])
        self.assertIsNone(summary['deviation_ranges'])
        explanation = summary['status_explanations']['formulation']
        self.assertRegex(explanation, r'^Nutrient targets are not all met: \d+ missed\. ')
        for name, content in outputs.items():
            self.assertFalse('outside the' in content, name)
            for words in UNTRUE:
                self.assertFalse(words in content, f'{name}: {words}')


if __name__ == '__main__':
    unittest.main()
