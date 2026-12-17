# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""``flahax mix --plain`` heads step 5 before the pH reagent questions and
names an acid "Acid", as the sheet and the full-screen result do (#547).
"""

import json
import unittest

from tests.mix_cli_support import BALANCED, MixCliCase, water


class PlainStepFiveTests(MixCliCase):
    """#547: the plain interview heads step 5 and names an acid "Acid"."""

    def test_step_five_has_its_heading_before_the_reagent_questions(self):
        code, lines, _ = self.full()
        self.assertIn(code, (0, 3), lines)
        fertilizers = lines.index('4/5 Fertilizers available')
        step5 = next(i for i, line in enumerate(lines) if line.startswith('5/5 '))
        reagents = lines.index('pH reagents')
        self.assertLess(fertilizers, step5)
        self.assertLess(step5, reagents)
        self.assertEqual(len([line for line in lines if line.startswith('5/5 ')]), 1, lines)

    def test_an_acid_is_named_acid_in_the_plain_result(self):
        code, lines, target = self.full(water_answers=water('well', BALANCED, alkalinity='2'))
        self.assertIn(code, (0, 3), lines)
        summary = json.loads((target / 'summary.json').read_text(encoding='utf-8'))
        selected = summary['ph']['selected']
        self.assertEqual(selected['direction'], 'acid')
        self.assertIn(f'Acid: {selected["product"]}', lines)
        self.assertFalse(any(line.startswith('pH reagent: ') for line in lines), lines)


if __name__ == '__main__':
    unittest.main()
