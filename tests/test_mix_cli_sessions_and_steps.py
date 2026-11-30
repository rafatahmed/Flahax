# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Interactive flahax mix: test_mix_cli_sessions_and_steps."""

import json
import os
from pathlib import Path
import unittest
from flahax.mix_cli import main
from flahax.mix_store import Store
from tests.mix_cli_support import CATALOGUE, END, MixCliCase, NITRIC, RO, TOMATO


class MixSessionsAndStepsTests(MixCliCase):
    def test_second_run_from_session_asks_nothing(self):
        code, _, first = self.full()
        self.assertEqual(code, 0)

        def refuse(prompt):
            raise AssertionError(f'asked {prompt!r}')

        lines = []
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            code = main(
                ['sessions/tomato-howard-resh-ro'],
                ask=refuse,
                say=lambda *a: lines.append(' '.join(a)),
            )
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0, lines)
        again = json.loads(
            (Path(self.tmp.name) / 'flahax-mix-tomato-howard-resh-ro/summary.json').read_text(
                'utf-8'
            )
        )
        before = json.loads((first / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(again['tanks'], before['tanks'])
        self.assertEqual(again['ph'], before['ph'])

    def test_small_batches_show_their_volume(self):
        code, lines, _ = self.run_mix(
            ['20', '20', '20', '', '', '2', '1'] + RO + TOMATO + CATALOGUE + NITRIC + END,
            '--output',
            str(Path(self.tmp.name) / 'tiny'),
        )
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertIn('Irrigation supplied: 1 L at 1:100', lines)
        self.assertTrue(any(line.startswith('Tank A: prepare') for line in lines))

    def test_first_run_tomato_ro_fill_mode(self):
        code, lines, target = self.full()
        self.assertEqual(code, 0, '\n'.join(lines))
        sheet = (target / 'batch-sheet.html').read_text(encoding='utf-8')
        summary = json.loads((target / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual([t['name'] for t in summary['tanks']['tanks']], ['A', 'B'])
        self.assertEqual(summary['status'], 'ready')
        self.assertEqual(summary['ph']['selected']['direction'], 'base')
        self.assertNotIn('do not mix', sheet.lower())
        self.assertIn('2,000 L of irrigation', sheet)
        self.assertEqual(
            summary['volumes'],
            {
                'irrigation_litres': 2000.0,
                'prepared_litres': {'A': 20.0, 'B': 20.0, 'acid': 20.0},
                'capacity_litres': {'A': 20.0, 'B': 20.0, 'acid': 20.0},
                'mode': 'fill',
            },
        )
        self.assertEqual(summary['tanks']['temperature_c'], 20)
        self.assertTrue(any(line.startswith('Tank A') for line in lines), lines)
        head = [line for line in lines if line.startswith('FlahaX') and ' - ' in line][-1]
        self.assertTrue(head.endswith(' - calculation complete, not physically validated'), head)
        self.assertTrue(any(line.startswith('  [ ] ') for line in lines), lines)
        self.assertFalse(any('precipitation risk' in line for line in lines), lines)
        self.assertFalse(any(line.startswith('Acid container:') for line in lines), lines)
        store = Store(self.home)
        self.assertEqual(store.list('sessions'), ['tomato-howard-resh-ro'])
        session = store.load('sessions', 'tomato-howard-resh-ro')
        self.assertEqual(
            session['spec'],
            {
                'tank_litres': {'A': 20.0, 'B': 20.0, 'acid': 20.0},
                'ratio': 100.0,
                'temperature_c': 20.0,
                'mode': 'fill',
                'irrigation_litres': None,
            },
        )
        self.assertEqual(
            (
                session['water'],
                session['formula'],
                session['store'],
                session['acids'],
                session['ph'],
                session['depth'],
            ),
            ('ro', 'Tomato (Howard Resh)', 'catalogue', [], 5.8, 1),
        )
        self.assertEqual(
            store.load('reagents', session['reagent_store'])[-1]['massFraction'],
            0.6,
        )

    def test_formula_step_lists_every_formula_on_enter(self):
        # The first field-test session: fertilizer names typed at the
        # formula step, then Enter, which used to loop.
        from flahax import load_library

        names = [f['name'] for f in load_library()['formulas']]
        pick = str(names.index('Tomato (Howard Resh)') + 1)
        code, lines, target = self.full(formula=['1', 'MKP', '20-20-20', '', pick])
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertTrue(
            any(
                "Nothing matches 'mkp'; press Enter to see the whole list." in line
                for line in lines
            ),
            lines,
        )
        self.assertTrue(any(line == f'  {pick}  Tomato (Howard Resh)' for line in lines), lines)
        self.assertTrue(any('your fertilizers come in step 4' in line for line in lines), lines)
        self.assertFalse(any('This one is needed' in line for line in lines))
        summary = json.loads((target / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['title'], 'Tomato (Howard Resh)')


if __name__ == '__main__':
    unittest.main()
