# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The batch report describes the recipe to weigh in one consistent way
(#519 targets met, #520 the pH before adjustment, #521 product notes).
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flahax import batch_request
from flahax.batch_cli import main
from flahax.canonical_result import digest
from flahax.engine import counterion_note, load_library
from flahax.evaluated_remedies import weighed_recommendation
from flahax.grower_sheet import render_mix_sheet, target_rows
from flahax.ph_adjustment import _product_notes
from flahax.report_format import grams, number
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


class RecipeSelectionTests(unittest.TestCase):
    def test_no_selection_prefers_the_unadjusted_fit_over_rejected_candidates(self):
        initial, unadjusted = {'salts': ['initial']}, {'salts': []}
        rejected = SimpleNamespace(recommendation={'salts': ['rejected']})
        plan = SimpleNamespace(
            selected=None, candidates=[rejected], unadjusted_recommendation=unadjusted
        )
        workflow = SimpleNamespace(
            recommendation=initial, stages={'ph_adjustment': SimpleNamespace(value=plan)}
        )
        self.assertIs(weighed_recommendation(workflow), unadjusted)
        # A present but incomplete record must not silently select
        # the original doses.
        plan.unadjusted_recommendation = {}
        self.assertIs(weighed_recommendation(workflow), plan.unadjusted_recommendation)
        plan.unadjusted_recommendation = None
        self.assertIs(weighed_recommendation(workflow), initial)


class CucumberBatchTests(unittest.TestCase):
    """The trial run in #519 to #521 (Cucumber on RO water, pH 5.8)."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'out'
            arguments = ['--formula', 'Cucumber (Howard Resh)', '--water', 'ro', '--ph', '5.8']
            with (
                contextlib.redirect_stdout(io.StringIO()),
                patch.object(
                    batch_request, 'summarize_batch', wraps=batch_request.summarize_batch
                ) as summarize,
            ):
                code = main(
                    [*arguments, '--available-tanks', '2', '--output', str(out), '--quiet']
                )
            cls.summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
            cls.sheet = (out / 'batch-sheet.html').read_text(encoding='utf-8')
            cls.report = (out / 'report.html').read_text(encoding='utf-8')
        cls.code = code
        cls.workflow = summarize.call_args.args[0]

    def test_selected_doses_warnings_and_identity(self):
        workflow, s = self.workflow, self.summary
        plan = workflow.stages['ph_adjustment'].value
        recipe = plan.selected.recommendation
        self.assertIs(weighed_recommendation(workflow), recipe)
        identity = s['calculation_identity']
        self.assertEqual(identity['result_id'], workflow.canonical_result.result_id)
        self.assertEqual(identity['recipe_sha256'], digest(recipe))
        self.assertEqual(identity['state_sha256'], digest(plan.selected.target))
        initial = workflow.recommendation
        self.assertIn('Potassium Nitrate', {p['name'] for p in initial['salts']})
        self.assertTrue(set(recipe['warnings']) <= set(s['warnings']))
        self.assertFalse((set(initial['warnings']) - set(recipe['warnings'])) & set(s['warnings']))
        doses = {p['name']: p['gramsPerLitre'] * s['batch_litres'] for p in recipe['salts']}
        self.assertEqual({p['name']: p['gramsPerBatch'] for p in s['formulation']['salts']}, doses)
        targets = {r['symbol']: r['final'] for r in recipe['rows'] if r['target'] is not None}
        rows = s['formulation']['rows']
        self.assertEqual(
            {r['symbol']: r['final'] for r in rows if r['target'] is not None}, targets
        )
        self.assertNotIn('Calmag', {p['name'] for p in initial['salts']})
        grower = render_mix_sheet(s)
        for page in (self.sheet, self.report, grower):
            visible = page.split('<pre id="flahax-result-data">')[0]
            self.assertIn('Calmag', visible)
            self.assertIn(grams(doses['Calmag']).split()[0], visible)
            self.assertNotIn('Potassium Nitrate', visible)

    def test_the_report_and_sheet_describe_the_recipe_to_weigh(self):
        self.assertEqual(self.code, 0)
        s = self.summary
        plan = self.workflow.stages['ph_adjustment'].value
        self.assertEqual(s['ph']['unadjusted_ph'], plan.unadjusted_ph)
        self.assertEqual(s['ph']['mixed_ph'], plan.selected.mixed.ph)
        first, mixed = number(plan.unadjusted_ph, 2), number(plan.selected.mixed.ph, 2)
        self.assertNotEqual(first, mixed)
        grower = render_mix_sheet(s, depth=2)
        self.assertIn(f'after fertilizers {mixed}', grower)
        self.assertFalse(any(row['outside'] for row in target_rows(s)))
        missed, inside = target_attainment(s)
        self.assertEqual(missed, 0)
        self.assertGreater(inside, 0)
        for page in (self.report, self.sheet):
            self.assertIn(f'Before adjustment: pH {mixed} for the recipe to weigh', page)
            self.assertIn(
                f'the first recipe, fitted without the reagent, mixed at pH {first}', page
            )
            self.assertIn(
                f'Nutrient targets met: yes, {inside} inside the acceptable range.', page
            )
            self.assertNotIn('Nutrient targets are not all met', page)
        dosed = {salt['name'] for salt in s['formulation']['salts']}
        self.assertNotIn('Potassium Nitrate', dosed)
        self.assertFalse(any('Potassium Nitrate (KNO3) was dosed' in w for w in s['warnings']))
        self.assertTrue(
            any(w.startswith('Fit includes formula counterion') for w in s['warnings'])
        )


if __name__ == '__main__':
    unittest.main()
