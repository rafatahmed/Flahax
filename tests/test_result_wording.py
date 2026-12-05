# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The words for the recipe verdict and the matrix, and where the renderers show them."""

import unittest

from flahax import VolumeLitres, load_library, plan_fertilizer_workflow, summarize_batch
from flahax.canonical_result import seal_summary
from flahax.grower_sheet import render_mix_sheet
from flahax.report_html import render_batch_sheet, render_report
from flahax.result_wording import (
    PREPARATION_WORDS,
    STATUS_TEXT,
    STATUS_WORDS,
    diagnostic_reason,
    matrix_lines,
    matrix_rows,
    matrix_tone,
    reagent_line,
    reagent_preparation,
    reagent_preparation_lines,
    review_reason,
)
from flahax.status_matrix import assemble, finding


def potassium_nitrate_summary():
    product = next(p for p in load_library()['salts'] if p['name'] == 'Potassium Nitrate')
    workflow = plan_fertilizer_workflow(
        [product], {'K': 38.672}, {}, 6, final_volume=VolumeLitres(100)
    )
    return summarize_batch(workflow, [product], title='Witness', water_label='Zero')


def with_matrix(summary, findings):
    """The summary with a given matrix and its verdict, sealed again."""
    changed = {k: v for k, v in summary.items() if k != 'export_identity'}
    changed['matrix'] = assemble(findings)
    changed['status'] = changed['matrix']['recipe']
    return seal_summary(changed)


def reagent_summary(status, dose_ml):
    """The fields the reagent wording reads: a 100 L acid stock and a chosen dose."""
    chosen = {
        'volume_ml_per_batch': dose_ml,
        'direction': 'acid',
        'product': 'Nitric acid',
        'product_id': 'nitric',
        'formula': 'HNO3',
        'mass_fraction': 0.6,
        'density_kg_per_l': 1.37,
    }
    return {
        'status': status,
        'batch_litres': 10000,
        'ph': {
            'selected': chosen,
            'direction': 'acid',
            'target_ph': 5.8,
            'mixed_ph': 7.0,
            'unadjusted_ph': 7.0,
        },
        'volumes': {'prepared_litres': {'A': 100, 'acid': 100}},
        'tanks': {'injection_ratio': 100},
    }


class ReagentRefusalTests(unittest.TestCase):
    def test_a_blocked_recipe_gets_no_reagent_quantities(self):
        planned = reagent_summary('ready', 500)
        self.assertEqual(reagent_preparation(planned)['status'], 'planned')
        self.assertIn('500', ' '.join(reagent_preparation_lines(planned)))
        blocked = reagent_summary('blocked', 500)
        self.assertIsNone(reagent_preparation(blocked))
        self.assertEqual(reagent_preparation_lines(blocked), [])

    def test_a_dose_larger_than_the_reagent_stock_is_refused(self):
        # 100 L of stock holds 100 000 mL; one millilitre more cannot fit.
        oversize = reagent_summary('ready', 100001)
        self.assertEqual(reagent_preparation(oversize)['status'], 'blocked')
        for said in (reagent_line(oversize), ' '.join(reagent_preparation_lines(oversize))):
            self.assertIn('Do not prepare this stock', said)
            self.assertNotIn('Add ', said)
        self.assertNotIn('Do not prepare', reagent_line(reagent_summary('ready', 100000)))


class DiagnosticReasonTests(unittest.TestCase):
    def test_a_blocked_recipe_is_not_usable_as_planned(self):
        self.assertEqual(diagnostic_reason({'status': 'blocked'}), 'not usable as planned')

    def test_a_preparation_that_does_not_fit_is_named(self):
        matrix = assemble([finding('preparation', 'does_not_fit', 'too_many_tanks', 'x')])
        self.assertEqual(
            diagnostic_reason({'status': 'ready', 'matrix': matrix}),
            'preparation does not fit your equipment',
        )

    def test_a_blocked_recipe_wins_over_a_preparation_that_does_not_fit(self):
        matrix = assemble([finding('preparation', 'does_not_fit', 'too_many_tanks', 'x')])
        self.assertEqual(
            diagnostic_reason({'status': 'blocked', 'matrix': matrix}), 'not usable as planned'
        )

    def test_a_ready_recipe_that_fits_or_is_not_verified_is_not_diagnostic(self):
        unchecked = finding('preparation', 'not_verified', 'solubility_not_checked', 'x')
        for findings in ([], [unchecked]):
            matrix = assemble(findings)
            self.assertIsNone(diagnostic_reason({'status': 'ready', 'matrix': matrix}))
        self.assertIsNone(diagnostic_reason({'status': 'requires_review'}))


class WordingTests(unittest.TestCase):
    def test_blocked_wording_makes_no_safety_claim(self):
        self.assertEqual(STATUS_WORDS['blocked'], 'not usable as planned')
        said = ' '.join([*STATUS_WORDS.values(), *(text for _, text in STATUS_TEXT.values())])
        self.assertNotIn('do not mix', said.lower())
        self.assertNotIn('safe', said.lower())

    def test_ready_wording_is_not_a_validation_claim(self):
        self.assertIn('not physically validated', STATUS_WORDS['ready'])
        self.assertIn('not physically validated', STATUS_TEXT['ready'][1])

    def test_preparation_words(self):
        self.assertEqual(
            PREPARATION_WORDS,
            {
                'fits': 'fits your equipment',
                'not_verified': 'not verified',
                'does_not_fit': 'does not fit',
            },
        )


class MatrixLinesTests(unittest.TestCase):
    def test_matrix_lines_name_every_kind(self):
        matrix = assemble(
            [
                finding(
                    'target_fit', 'requires_review', 'target_missed', 'S is 41 % below target'
                ),
                finding('chemical_stability', 'requires_review', 'precipitation_risk', 'brushite'),
                finding('model_basis', 'requires_review', 'ph_not_planned', 'pH not planned'),
            ]
        )
        text = '\n'.join(matrix_lines({'matrix': matrix}))
        for expected in (
            'Target fit: review required - S is 41 % below target',
            'Chemical stability: review required - brushite',
            'Model basis: review required - pH not planned',
            'Preparation: fits your equipment',
        ):
            self.assertIn(expected, text)

    def test_ready_cells_without_findings_are_left_out(self):
        lines = matrix_lines({'matrix': assemble([])})
        self.assertEqual(lines, ['Preparation: fits your equipment'])

    def test_matrix_lines_are_empty_without_a_matrix(self):
        self.assertEqual(matrix_lines({}), [])
        self.assertEqual(matrix_rows({}), [])

    def test_preparation_line_names_the_need(self):
        matrix = assemble(
            [
                finding(
                    'preparation',
                    'does_not_fit',
                    'too_many_tanks',
                    'needs 3 nutrient tanks, 2 declared',
                )
            ]
        )
        self.assertIn(
            'Preparation: does not fit - needs 3 nutrient tanks, 2 declared',
            matrix_lines({'matrix': matrix}),
        )

    def test_an_assumed_tank_count_is_named_in_the_preparation_line(self):
        undeclared = {'matrix': assemble([]), 'tanks': {'available_tanks_declared': False}}
        self.assertIn(
            'Preparation: fits your equipment (two tanks assumed; none declared)',
            matrix_lines(undeclared),
        )
        declared = {'matrix': assemble([]), 'tanks': {'available_tanks_declared': True}}
        self.assertEqual(matrix_lines(declared), ['Preparation: fits your equipment'])

    def test_rows_carry_a_tone(self):
        matrix = assemble(
            [
                finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'Na over'),
                finding('preparation', 'not_verified', 'solubility_not_checked', 'x'),
            ]
        )
        tones = dict(matrix_rows({'matrix': matrix}))
        self.assertEqual(tones['Target fit: blocked - Na over'], 'error')
        self.assertEqual(tones['Preparation: not verified - x'], 'warn')

    def test_a_message_repeated_in_a_cell_is_shown_once(self):
        matrix = assemble(
            [
                finding(
                    'target_fit', 'requires_review', 'target_missed', 'S is 41 % below target'
                ),
                finding(
                    'target_fit', 'requires_review', 'target_missed', 'S is 41 % below target'
                ),
                finding('target_fit', 'requires_review', 'range_unmet', 'Ca range unmet'),
            ]
        )
        line = next(
            row for row in matrix_lines({'matrix': matrix}) if row.startswith('Target fit')
        )
        self.assertEqual(
            line, 'Target fit: review required - S is 41 % below target; Ca range unmet'
        )

    def test_sentences_in_a_cell_join_without_a_stray_full_stop(self):
        matrix = assemble(
            [
                finding('preparation', 'not_verified', 'solubility_not_checked', 'A: one.'),
                finding('preparation', 'not_verified', 'solubility_not_checked', 'B: two.'),
                finding('target_fit', 'requires_review', 'target_missed', 'C three.'),
                finding('target_fit', 'requires_review', 'range_unmet', 'D four.'),
            ]
        )
        lines = matrix_lines({'matrix': matrix})
        self.assertIn('Preparation: not verified - A: one; B: two.', lines)
        self.assertIn('Target fit: review required - C three; D four.', lines)


class MatrixToneTests(unittest.TestCase):
    def test_the_tone_follows_the_worst_state_that_asks_for_attention(self):
        cases = (
            ([], None),
            ([finding('preparation', 'not_verified', 'solubility_not_checked', 'x')], None),
            ([finding('model_basis', 'requires_review', 'ph_not_planned', 'x')], 'warn'),
            ([finding('target_fit', 'blocked', 'declared_maximum_exceeded', 'x')], 'error'),
            ([finding('preparation', 'does_not_fit', 'too_many_tanks', 'x')], 'error'),
        )
        for findings, tone in cases:
            with self.subTest(tone=tone, findings=len(findings)):
                self.assertEqual(matrix_tone({'matrix': assemble(findings)}), tone)
        self.assertIsNone(matrix_tone({}))


class ReviewReasonTests(unittest.TestCase):
    def test_a_model_basis_finding_is_part_of_the_reason(self):
        base = potassium_nitrate_summary()
        summary = with_matrix(
            base,
            [
                finding(
                    'model_basis',
                    'requires_review',
                    'ionic_strength',
                    'ionic strength 0.2 mol/kg is beyond the activity model',
                )
            ],
        )
        self.assertIn(
            'Ionic strength 0.2 mol/kg is beyond the activity model.', review_reason(summary)
        )

    def test_a_model_basis_message_already_in_the_reason_is_not_repeated(self):
        base = potassium_nitrate_summary()
        message = 'pH adjustment could not be verified'
        summary = with_matrix(
            base, [finding('model_basis', 'requires_review', 'ph_plan_unverified', message)]
        )
        summary = dict(summary, ph=dict(summary.get('ph') or {}, unadjusted_ph=None))
        self.assertEqual(review_reason(summary).count(message), 1)


class RenderedMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = potassium_nitrate_summary()
        cls.ready = with_matrix(base, [])
        cls.needs_tanks = with_matrix(
            base, [finding('preparation', 'does_not_fit', 'too_many_tanks', 'needs 3 tanks')]
        )

    def test_ready_sheet_uses_the_ok_style_and_the_plain_words(self):
        html = render_mix_sheet(self.ready)
        self.assertIn('class="box ok"', html)
        self.assertIn('Calculation complete, not physically validated', html)

    def test_preparation_that_does_not_fit_is_shown_beside_a_ready_recipe(self):
        for render in (render_mix_sheet, render_report, render_batch_sheet):
            with self.subTest(render=render.__name__):
                html = render(self.needs_tanks)
                self.assertIn('Preparation: does not fit - needs 3 tanks', html)
                self.assertNotIn('do not mix', html.lower())

    def test_quantities_are_diagnostic_when_the_preparation_does_not_fit(self):
        sheet = render_mix_sheet(self.needs_tanks)
        self.assertIn('not to be prepared (preparation does not fit your equipment)', sheet)
        self.assertNotIn('class="tick"', sheet)
        self.assertIn('Preparation: does not fit - needs 3 tanks', sheet)
        batch = render_batch_sheet(self.needs_tanks)
        self.assertNotIn('Weigh and dissolve', batch)
        self.assertIn('Diagnostic quantities', batch)
        self.assertIn('preparation does not fit your equipment', batch)
        report = render_report(self.needs_tanks)
        self.assertIn('Diagnostic recipe quantities', report)
        self.assertNotIn('Products to weigh', report)

    def test_the_recipe_stays_ready_and_a_fitting_preparation_still_weighs(self):
        self.assertEqual(self.needs_tanks['status'], 'ready')
        self.assertIn('Weigh and dissolve', render_batch_sheet(self.ready))
        self.assertIn('Products to weigh', render_report(self.ready))
        self.assertIn('class="tick"', render_mix_sheet(self.ready))

    def test_a_summary_without_a_matrix_renders_without_matrix_lines(self):
        legacy = {k: v for k, v in self.ready.items() if k not in ('matrix', 'export_identity')}
        html = render_mix_sheet(seal_summary(legacy))
        self.assertNotIn('Preparation:', html)


if __name__ == '__main__':
    unittest.main()
