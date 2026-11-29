# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower depth is one clean page; chemistry notes stay at the agronomist depth (#385)."""

import json
from pathlib import Path
import re
import tempfile
import unittest

from flahax.batch_request import BatchOptions, run_batch
from flahax.grower_sheet import key_reasons, render_mix_sheet
from flahax.mix_cli import summarize
from flahax.report_format import number
from tests.test_water_only_incidental import TARGETS, WATER

TANKS = {'A': 100.0, 'B': 100.0, 'acid': 10.0}
CUCUMBER = dict(
    water='ro',
    formula='Cucumber (Howard Resh)',
    ratio=100,
    ph=6.0,
    volume=10000.0,
    tank_litres=TANKS,
    limit=[('N_NH4', 15.0), ('Na', 5.0)],
)
CHEMISTRY_NOTES = ('not balanced', 'stored assay', 'supersaturated')


def visible(sheet):
    """The page without its collapsed evidence block, which holds the exact summary."""
    return re.sub(r'<details.*?</details>', '', sheet, flags=re.S)


def cli_lines(summary):
    lines = []
    summarize(summary, lines.append)
    return lines


class GrowerLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ready = run_batch(BatchOptions(**CUCUMBER))
        cls.review = run_batch(BatchOptions(**dict(CUCUMBER, limit=[])))
        # A water that already holds more sodium than the declared maximum: a real block.
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / 'water.json').write_text(json.dumps(WATER), encoding='utf-8')
        (root / 'targets.json').write_text(json.dumps(TARGETS), encoding='utf-8')
        cls.blocked = run_batch(
            BatchOptions(
                water=str(root / 'water.json'),
                targets=str(root / 'targets.json'),
                volume=10000.0,
                ratio=100,
                ph=6.0,
                acid=['HNO3:0.65:1.3'],
                tank_litres=TANKS,
                limit=[('Na', 100.0)],
            )
        )

    def test_the_scenarios_cover_ready_review_and_blocked(self):
        self.assertEqual(
            (self.ready['status'], self.review['status'], self.blocked['status']),
            ('ready', 'requires_review', 'blocked'),
        )
        notes = ' '.join(self.ready['warnings'])
        for fragment in CHEMISTRY_NOTES:
            self.assertIn(fragment, notes)  # the notes exist; the layout decides where they show

    def test_the_grower_sheet_shows_what_the_solution_will_contain(self):
        sheet = render_mix_sheet(self.ready, depth=1)
        self.assertIn('What the solution will contain', sheet)
        for nutrient in ('Nitrate (NO3-N)', 'Calcium (Ca)', 'Magnesium (Mg)', 'Iron (Fe)'):
            with self.subTest(nutrient):
                self.assertIn(nutrient, sheet)
        rows = {r['symbol']: r for r in self.ready['formulation']['rows'] if r['target']}
        row = re.search(r'<tr><td>Calcium.*?</tr>', sheet).group(0)
        self.assertIn(number(rows['Ca']['target'], 2), row)
        self.assertIn(number(rows['Ca']['final'], 2), row)

    def test_the_agronomist_sheet_keeps_the_full_table_and_every_note(self):
        sheet = visible(render_mix_sheet(self.ready, depth=2))
        self.assertIn('Nutrients, mg/L in the irrigation solution', sheet)
        self.assertNotIn('What the solution will contain', sheet)
        for fragment in CHEMISTRY_NOTES:
            with self.subTest(fragment):
                self.assertIn(fragment, sheet)

    def test_the_grower_sheet_leaves_the_chemistry_notes_out(self):
        sheet = visible(render_mix_sheet(self.ready, depth=1))
        for fragment in CHEMISTRY_NOTES:
            with self.subTest(fragment):
                self.assertNotIn(fragment, sheet)

    def test_the_grower_sheet_ends_with_one_line_counting_the_notes(self):
        sheet = render_mix_sheet(self.ready, depth=1)
        count = len(self.ready['warnings']) - len(key_reasons(self.ready))
        self.assertIn(f'{count} notes for your agronomist', sheet)
        self.assertNotIn('notes for your agronomist', render_mix_sheet(self.ready, depth=2))

    def test_only_blocking_reasons_are_key_reasons(self):
        self.assertEqual(key_reasons(self.ready), [])
        self.assertEqual(key_reasons(self.review), [])
        reasons = key_reasons(self.blocked)
        self.assertTrue(reasons)
        self.assertTrue(
            all(
                'exceeds the declared' in r
                or r.startswith(('formulation:', 'ph_'))
                or 'does not dissolve' in r
                for r in reasons
            ),
            reasons,
        )

    def test_a_review_sheet_shows_its_one_reason(self):
        sheet = visible(render_mix_sheet(self.review, depth=1))
        self.assertIn('incidental nutrients with no declared maximum', sheet)
        for fragment in CHEMISTRY_NOTES:
            self.assertNotIn(fragment, sheet)

    def test_a_blocked_sheet_still_shows_the_blocking_reason(self):
        sheet = render_mix_sheet(self.blocked, depth=1)
        self.assertIn('exceeds the declared', sheet)

    def test_the_terminal_result_has_no_chemistry_note_lines(self):
        lines = cli_lines(self.ready)
        self.assertEqual([x for x in lines if x.startswith('  ! ')], [])
        for fragment in CHEMISTRY_NOTES:
            self.assertFalse([x for x in lines if fragment in x], fragment)

    def test_the_terminal_result_shows_targets_against_achieved_before_the_tanks(self):
        lines = cli_lines(self.ready)
        start = next(i for i, x in enumerate(lines) if x.startswith('Nutrients'))
        tanks = next(i for i, x in enumerate(lines) if x.startswith('Tank A'))
        self.assertLess(start, tanks)
        table = lines[start:tanks]
        self.assertTrue(any('Calcium' in x or 'Ca' in x.split() for x in table), table)
        self.assertTrue(all('%' in x for x in table[1:] if x.strip() and 'Irrigation' not in x))

    def test_the_terminal_result_counts_the_notes_in_one_line(self):
        lines = cli_lines(self.ready)
        count = len(self.ready['warnings']) - len(key_reasons(self.ready))
        notes = [x for x in lines if 'notes for your agronomist' in x]
        self.assertEqual(len(notes), 1)
        self.assertIn(f'{count} notes for your agronomist', notes[0])

    def test_the_terminal_result_of_a_blocked_recipe_keeps_the_reason(self):
        lines = cli_lines(self.blocked)
        self.assertTrue(any('exceeds the declared' in x for x in lines), lines)


if __name__ == '__main__':
    unittest.main()
