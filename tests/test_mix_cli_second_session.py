# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Interactive flahax mix: test_mix_cli_second_session."""

from pathlib import Path
import unittest
from tests.mix_cli_support import CATALOGUE, MixCliCase, NITRIC, RO


class MixSecondSessionTests(MixCliCase):
    def test_second_field_session_by_name_and_readable_grams(self):
        # Field test 2026-10-23: 100 L tanks with a 10 L acid container,
        # saved as 'tomato stage 1'.
        spec = ['100', '100', '10', '', '', '1']
        stage1 = ['1', 'tomato stage.1']
        code, lines, _ = self.run_mix(
            spec + RO + stage1 + CATALOGUE + NITRIC + ['6', '1', 'tomato stage 1'],
            '--output',
            str(Path(self.tmp.name) / 'first'),
        )
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertIn('Irrigation supplied: 10,000 L at 1:100', lines)
        self.assertTrue(any('first reagent fill 10 L' in line for line in lines))
        self.assertTrue(any('10 fills total (9 refills)' in line for line in lines))
        self.assertTrue(any(line.startswith('Tank A: prepare') for line in lines))
        self.assertFalse(any('not to be prepared' in line for line in lines))
        weights = [line for line in lines if line.startswith('  [ ] ')]
        self.assertTrue(weights)
        self.assertFalse([line for line in weights if line.endswith(': 0 g')], weights)
        for typed in (
            ['Tomato', 'Stage.1'],
            ['tomato', 'stage', '1'],
            ['sessions/Tomato', 'Stage', '1'],
        ):
            with self.subTest(typed=typed):
                code, again, _ = self.run_mix(
                    [], *typed, '--output', str(Path(self.tmp.name) / '-'.join(typed))
                )
                self.assertEqual(code, 0, '\n'.join(again))
        code, listed, _ = self.run_mix([], 'sessions')
        self.assertEqual((code, listed), (0, ['Saved sessions: tomato-stage-1']))
        code, missing, _ = self.run_mix([], 'sessions/x')
        self.assertEqual(code, 1)
        self.assertIn("Saved: tomato-stage-1", missing[-1])


if __name__ == '__main__':
    unittest.main()
