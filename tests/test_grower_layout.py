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
from flahax.mix_results import results_lines
from flahax.report_html import render_report
from flahax.mix_cli import summarize
from flahax.grower_sheet import difference_text, pair_text, readable
from flahax.result_wording import missed_rows, review_reason
from flahax.terminal import glyphs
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
# #521: the weighed Cucumber recipe doses no potassium nitrate, so its stored-assay
# note is gone; the counterion sodium note stands for the product notes.
CHEMISTRY_NOTES = ('not balanced', 'counterion sodium', 'supersaturated')


def visible(sheet):
    """The page without its collapsed evidence block, which holds the exact summary."""
    return re.sub(r'<details.*?</details>|<style.*?</style>', '', sheet, flags=re.S)


def cli_lines(summary):
    lines = []
    summarize(summary, lines.append)
    return lines


class GrowerLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ready = run_batch(BatchOptions(**CUCUMBER))
        cls.review = run_batch(
            BatchOptions(
                **dict(CUCUMBER, limit=[], ammonium_allowance_percent=0, trace_sodium_mg_per_l=0)
            )
        )
        cls.strict = run_batch(BatchOptions(**dict(CUCUMBER, range_percent=0)))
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
        target, achieved = pair_text(rows['Ca']['target'], rows['Ca']['final'])
        self.assertIn(f'>{target}<', row)
        self.assertIn(f'>{achieved}<', row)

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

    def test_a_miss_inside_the_range_is_not_a_miss_anywhere(self):
        self.assertEqual(missed_rows(self.ready), [])
        reason = review_reason(self.review)
        for fragment in ('missed', 'below target', 'above target'):
            with self.subTest(fragment):
                self.assertNotIn(fragment, reason)
        self.assertNotIn('class="num hi"', visible(render_mix_sheet(self.review, depth=2)))
        nutrients = results_lines(self.review, 1, 120, 60, 0, glyphs('utf-8'), 'out')
        self.assertFalse([x for x in nutrients if 'targets missed' in x], nutrients)

    def test_a_miss_outside_the_range_is_named_the_same_everywhere(self):
        misses = {r['symbol'] for r in missed_rows(self.strict)}
        self.assertIn('Ca', misses)
        self.assertIn('nutrient targets missed in total', review_reason(self.strict))
        self.assertIn('class="num hi"', visible(render_mix_sheet(self.strict, depth=2)))
        row = re.search(r'<tr><td>Calcium.*?</tr>', render_mix_sheet(self.strict, depth=1)).group(
            0
        )
        self.assertIn('class="num hi"', row)
        self.assertNotIn(
            'class="num hi"',
            re.search(r'<tr><td>Calcium.*?</tr>', render_mix_sheet(self.ready, depth=1)).group(0),
        )

    def test_the_table_is_written_evenly(self):
        for name, summary in (('sheet', self.ready), ('review', self.review)):
            cells = re.findall(
                r'<td class="num[^"]*">([^<]*)</td>',
                re.search(
                    r'What the solution will contain.*?</table>',
                    render_mix_sheet(summary, 1),
                    re.S,
                ).group(0),
            )
            with self.subTest(name):
                self.assertTrue(cells)
                for value in cells:
                    if value.endswith('%'):
                        self.assertRegex(value, r'^(0\.0 %|[+-]\d+\.\d %)$')
                        self.assertNotIn('-0.0', value)
                        self.assertNotIn('+0.0', value)
                    else:
                        self.assertRegex(value, r'^\d[\d,]*\.\d{1,2}$')
        lines = [x for x in cli_lines(self.ready) if x.startswith('  ') and ' / ' in x]
        self.assertTrue(lines)
        for line in lines:
            self.assertNotRegex(line, r'[+-]0\.0 %')

    def test_a_target_and_its_achieved_value_share_their_decimals(self):
        self.assertEqual(pair_text(140.0, 149.72), ('140.0', '149.7'))
        self.assertEqual(pair_text(3.0, 3.0000261), ('3.00', '3.00'))
        self.assertEqual(pair_text(0.07, 0.0699999), ('0.07', '0.07'))
        self.assertEqual(pair_text(8.0, 9.5), ('8.00', '9.50'))
        self.assertEqual(pair_text(8.0, 12.5), ('8.0', '12.5'))  # one decimal from 10 mg/L up
        self.assertEqual(pair_text(1500.0, 1499.96), ('1,500.0', '1,500.0'))

    def test_a_difference_never_shows_a_signed_zero(self):
        self.assertEqual(difference_text(0.0), '0.0 %')
        self.assertEqual(difference_text(-0.04), '0.0 %')
        self.assertEqual(difference_text(0.04), '0.0 %')
        self.assertEqual(difference_text(-5.84), '-5.8 %')
        self.assertEqual(difference_text(6.94), '+6.9 %')

    def test_the_agronomist_table_shows_no_signed_zero(self):
        for name, summary in (('ready', self.ready), ('blocked', self.blocked)):
            sheet = ' '.join(visible(render_mix_sheet(summary, depth=2)).split())
            screen = ' '.join(results_lines(summary, 1, 120, 80, 0, glyphs('utf-8'), 'out'))
            for where, text in (('sheet', sheet), ('screen', screen)):
                with self.subTest(name, where=where):
                    self.assertNotRegex(text, r'[+-]0\.00 \(')
                    self.assertNotRegex(text, r'[+-]0\.0 %')
                    self.assertIn('0.00 (0.0 %)', text)

    def test_the_qualifications_are_written_in_words_not_as_data_dumps(self):
        for name, summary in (('ready', self.ready), ('review', self.review)):
            sheet = ' '.join(visible(render_mix_sheet(summary, depth=1)).split())
            with self.subTest(name):
                for fragment in ('{', 'None', "'name'", 'molal'):
                    self.assertNotIn(fragment, sheet)
                self.assertIn('EC uncertainty components: numerical not quantified', sheet)
                self.assertRegex(sheet, r'Uncovered EC species \(\d+\), largest: .+? mol/kg')

    def test_the_report_names_the_same_misses_as_the_matrix(self):
        def card(summary):
            text = ' '.join(re.sub(r'<[^>]+>', ' ', render_report(summary)).split())
            return text

        inside = card(self.ready)
        self.assertRegex(inside, r'Targets met Yes 0 missed, \d+ inside the acceptable range')
        self.assertNotIn('Missed targets:', inside)
        self.assertNotIn('Not available', inside)
        outside = card(self.strict)
        self.assertRegex(outside, r'Targets met No \d+ missed')
        self.assertIn('Missed targets:', outside)
        self.assertRegex(outside, r'Ca [+-][\d.]+ mg/L .*conflicting_targets')

    def test_the_report_writes_a_small_difference_in_percent_not_as_a_long_figure(self):
        text = ' '.join(re.sub(r'<[^>]+>', ' ', render_report(self.blocked)).split())
        self.assertNotRegex(text, r'[+-]0\.0000\d+ mg/L')
        self.assertRegex(text, r'Fe 0\.838 0\.838 0\.0 %')

    def test_a_reason_is_listed_once_on_the_agronomist_sheet(self):
        sheet = ' '.join(visible(render_mix_sheet(self.blocked, depth=2)).split())
        reasons = key_reasons(self.blocked)
        self.assertTrue(reasons)
        for reason in reasons:
            with self.subTest(reason[:50]):
                self.assertEqual(sheet.count(readable(reason)), 1)


if __name__ == '__main__':
    unittest.main()
