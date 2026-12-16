# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The batch report describes the recipe to weigh in one consistent way
(#519 targets met, #520 the pH before adjustment, #521 product notes).
"""

import tempfile
import unittest
from pathlib import Path

from flahax.engine import counterion_note, load_library
from flahax.ph_adjustment import _product_notes
from flahax.result_wording import joint_verdict, status_explanations, target_attainment

JOINT = dict(
    reason='first_order_stationarity',
    iterations=13,
    evaluations=170,
    finalPh=5.8,
    chargeResidual=1e-14,
    chargeTolerance=2e-12,
)


def summary(finals, inside=(), unadjusted=4.89, mixed=4.59):
    """A minimal batch summary: N at 100 mg/L and K at 200 mg/L targets."""
    rows = [
        dict(symbol='N', target=100.0, final=finals[0]),
        dict(symbol='K', target=200.0, final=finals[1]),
    ]
    assessment = [dict(symbol=s, position='inside') for s in inside]
    return dict(
        formulation=dict(rows=rows, targets_met=all(r['final'] == r['target'] for r in rows)),
        deviation_ranges=dict(assessment=assessment) if inside else None,
        ph=dict(
            selected=dict(joint=JOINT),
            unadjusted_ph=unadjusted,
            mixed_ph=mixed,
            target_ph=5.8,
        ),
    )


class TargetsMetWordingTests(unittest.TestCase):
    """#519: a miss means outside the acceptable range, in every sentence;
    #540: with no range it is simply missed.
    """

    def test_misses_inside_the_range_are_met_in_both_sentences(self):
        s = summary([99.0, 205.0], inside=('N', 'K'))
        self.assertEqual(target_attainment(s), (0, 2))
        self.assertIn(
            'Nutrient targets met: yes, 2 inside the acceptable range.', joint_verdict(s)
        )
        self.assertTrue(
            status_explanations(s)['formulation'].startswith(
                'Nutrient targets are met within the acceptable range: 2 inside the range, '
                'none outside.'
            )
        )

    def test_without_a_range_a_miss_is_still_a_miss(self):
        s = summary([99.0, 200.0])
        self.assertEqual(target_attainment(s), (1, 0))
        self.assertIn('Nutrient targets met: no, 1 missed.', joint_verdict(s))
        self.assertTrue(
            status_explanations(s)['formulation'].startswith(
                'Nutrient targets are not all met: 1 missed. '
            )
        )

    def test_misses_on_both_sides_of_the_range_are_counted(self):
        s = summary([99.0, 205.0], inside=('K',))
        self.assertIn(
            'Nutrient targets met: no, 1 outside the acceptable range, 1 inside it.',
            joint_verdict(s),
        )
        self.assertTrue(
            status_explanations(s)['formulation'].startswith(
                'Nutrient targets are not all met: 1 outside the acceptable range, 1 inside it. '
            )
        )

    def test_exact_targets_keep_the_all_met_sentence(self):
        s = summary([100.0, 200.0])
        self.assertIn('Nutrient targets met: yes.', joint_verdict(s))
        self.assertTrue(
            status_explanations(s)['formulation'].startswith('All nutrient targets are met.')
        )

    def test_a_formulation_without_rows_falls_back_to_the_flag(self):
        explanation = status_explanations(dict(formulation=dict(targets_met=False)))
        self.assertTrue(
            explanation['formulation'].startswith('Nutrient targets are not all met. ')
        )


class BeforeAdjustmentWordingTests(unittest.TestCase):
    """#520: when the refit changes the pH, both recipes are named."""

    def test_two_recipes_are_named_when_their_ph_differs(self):
        self.assertTrue(
            joint_verdict(summary([100.0, 200.0])).startswith(
                'Before adjustment: pH 4.59 for the recipe to weigh (the first recipe, '
                'fitted without the reagent, mixed at pH 4.89), target 5.8. '
            )
        )

    def test_one_value_when_the_recipes_mix_at_the_same_ph(self):
        for mixed in (4.89, None):
            with self.subTest(mixed=mixed):
                self.assertTrue(
                    joint_verdict(summary([100.0, 200.0], mixed=mixed)).startswith(
                        'Before adjustment: pH 4.89, target 5.8. '
                    )
                )


class ProductNoteTests(unittest.TestCase):
    """#521: product notes describe the products and doses of the recipe."""

    @classmethod
    def setUpClass(cls):
        by_name = {p['name']: p for p in load_library()['salts']}
        cls.nitrate = by_name['Potassium Nitrate']
        cls.chelate = by_name['Iron EDTA']
        cls.sulfate = by_name['Potassium Sulfate']

    def test_notes_follow_the_products_still_dosed(self):
        first = [
            'Potassium Nitrate (KNO3) was dosed from its stored assay: N_NO3 assay 13%.',
            'Potassium Nitrate is included because it is the only source of N_NO3.',
            'Potassium Sulfate is included because K stayed short of its target without it.',
            counterion_note(9.9),
            'Goethite supersaturated (SI 0.129); no kinetic interpretation',
        ]
        products = [self.sulfate, self.chelate]
        doses = {self.sulfate['id']: 0.5, self.chelate['id']: 0.02}
        notes = _product_notes(first, products, doses)
        self.assertEqual(
            notes,
            [
                'Potassium Sulfate is included because K stayed short of its target without it.',
                'Goethite supersaturated (SI 0.129); no kinetic interpretation',
                notes[-1],
            ],
        )
        self.assertTrue(notes[-1].startswith('Fit includes formula counterion sodium'))
        self.assertNotEqual(notes[-1], counterion_note(9.9))

    def test_a_newly_dosed_product_gets_its_assay_note(self):
        notes = _product_notes([], [self.nitrate], {self.nitrate['id']: 0.1})
        self.assertEqual(len(notes), 1)
        self.assertIn('Potassium Nitrate (KNO3) was dosed from its stored assay:', notes[0])


class CucumberBatchTests(unittest.TestCase):
    """The trial run in #519, #520 and #521 (Cucumber on RO water, pH 5.8)."""

    def test_the_report_and_sheet_describe_the_recipe_to_weigh(self):
        import contextlib
        import io
        import json

        from flahax.batch_cli import main

        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'out'
            arguments = ['--formula', 'Cucumber (Howard Resh)', '--water', 'ro', '--ph', '5.8']
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(
                    [*arguments, '--available-tanks', '2', '--output', str(out), '--quiet']
                )
            s = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
            sheet = (out / 'batch-sheet.html').read_text(encoding='utf-8')
        self.assertEqual(code, 0)
        missed, inside = target_attainment(s)
        self.assertEqual(missed, 0)
        self.assertGreater(inside, 0)
        self.assertIn(f'Nutrient targets met: yes, {inside} inside the acceptable range.', sheet)
        self.assertNotIn('Nutrient targets are not all met', sheet)
        self.assertIn('for the recipe to weigh (the first recipe', sheet)
        dosed = {salt['name'] for salt in s['formulation']['salts']}
        self.assertNotIn('Potassium Nitrate', dosed)
        self.assertFalse(any('Potassium Nitrate (KNO3) was dosed' in w for w in s['warnings']))
        self.assertTrue(
            any(w.startswith('Fit includes formula counterion') for w in s['warnings'])
        )


if __name__ == '__main__':
    unittest.main()
