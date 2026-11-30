# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Grower outputs: test_grower_outputs_incidental."""

import unittest
from unittest import mock
from flahax import (
    VolumeLitres,
    plan_fertilizer_workflow,
    recommend,
    summarize_batch,
)
from flahax.nutrient_acceptance import assess_incidental, assessed_limits
from flahax.ph_adjustment import judge_candidate
from tests.catalogue_history import historical_catalogue
from tests.grower_outputs_support import (
    FORMULAS,
    IncidentalAssessmentCase,
    PACKAGED_FORMULAS,
    PACKAGED_PRODUCTS,
    PRODUCTS,
    RO,
)


class IncidentalAssessmentTests(IncidentalAssessmentCase):
    # 33c5df2 catalogue: its fixtures are test_grower_outputs' 33c5df2
    # PRODUCTS/FORMULAS, and the packaged Tomato (Howard Resh) recipe
    # mixes at pH 4.89, below the 5.8 target, so no acid candidate is
    # planned.
    def test_first_fit_and_refit_rate_ammonium_alike(self):
        self.enterContext(historical_catalogue())
        flow = plan_fertilizer_workflow(
            PRODUCTS,
            FORMULAS[self.TOMATO],
            {},
            5.8,
            final_volume=VolumeLitres(1000),
            equilibrium=RO,
            ph_adjustment=self.NITRIC,
        )
        first, refit = (
            self.row(flow.recommendation),
            self.row(
                next(
                    c.recommendation
                    for c in flow.stages['ph_adjustment'].value.candidates
                    if c.target is not None
                )
            ),
        )
        # G23/D1: no NH4-N target and no maximum, so no allowance is applied
        # and both fits send their NH4-N for review alike.
        self.assertEqual(first['assessment'], 'requires_review')
        self.assertEqual(first['maximumPpm'], refit['maximumPpm'])
        self.assertIsNone(first['maximumPpm'])
        self.assertEqual(refit['assessment'], 'requires_review')
        self.assertEqual(
            [
                r['symbol']
                for r in flow.recommendation['incidentalContributions']
                if r['assessment'] == 'requires_review'
            ],
            ['N_NH4', 'Na'],
        )  # no NH4-N or Na maximum was declared
        summary = summarize_batch(flow, PRODUCTS, title='Tomato', water_label='RO')
        message = summary['stages']['formulation'].get('message') or ''
        self.assertIn('Na', message)
        self.assertIn('N_NH4', message)
        self.assertIsNone(summary['formulation']['ammonium_allowance'])

    def test_each_incidental_names_the_products_that_supply_it(self):
        flow = plan_fertilizer_workflow(
            PACKAGED_PRODUCTS,
            PACKAGED_FORMULAS[self.TOMATO],
            {},
            5.8,
            final_volume=VolumeLitres(1000),
            equilibrium=RO,
            ph_adjustment=self.NITRIC,
        )
        selected = {s['name'] for s in flow.recommendation['salts']}
        sources = {
            p['name']
            for p in PACKAGED_PRODUCTS
            if p['name'] in selected and p['elements'].get('N_NH4', 0) > 0
        }
        self.assertTrue(sources)
        self.assertEqual(set(self.row(flow.recommendation)['source']), sources)
        summary = summarize_batch(flow, PACKAGED_PRODUCTS, title='Tomato', water_label='RO')
        rows = {r['symbol']: r for r in summary['formulation']['rows']}
        self.assertIn('Calcium Nitrate (ag grade)', rows['N_NH4']['source'])
        self.assertNotIn('source', rows['Ca'])

    # 33c5df2 catalogue: its fixtures are test_grower_outputs' 33c5df2
    # PRODUCTS/FORMULAS, and the packaged Tomato (Howard Resh) recipe
    # mixes at pH 4.89, below the 5.8 target, so no acid candidate is
    # planned.
    def test_explicit_ammonium_maximum_is_preserved_through_ph_candidates(self):
        self.enterContext(historical_catalogue())
        limits = {'Na': 50, 'N_NH4': 14}
        flow = plan_fertilizer_workflow(
            PRODUCTS,
            FORMULAS[self.TOMATO],
            {},
            5.8,
            final_volume=VolumeLitres(1000),
            equilibrium=RO,
            ph_adjustment=self.NITRIC,
            maximum_concentrations=limits,
        )
        stage = flow.stages['ph_adjustment']
        self.assertIsNotNone(stage.value.selected)
        self.assertNotEqual(stage.status, 'blocked')
        chosen = next(c for c in stage.value.candidates if c.target is not None)
        self.assertEqual(self.row(chosen.recommendation)['assessment'], 'within_limit')
        for candidate in stage.value.candidates:
            self.assertNotIn('N_NH4', candidate.message or '')
        self.assertNotIn('N_NH4', stage.message or '')
        seen = []

        def spy(rows, maxima=None):
            seen.append(assess_incidental(rows, maxima))
            return seen[-1]

        with mock.patch('flahax.ph_adjustment.assess_incidental', spy):
            status, _, message, _ = judge_candidate(chosen.recommendation, chosen.target, limits)
        self.assertNotIn(
            'N_NH4',
            [
                r['symbol']
                for r in seen[0]['incidentalContributions']
                if r['assessment'] == 'requires_review'
            ],
        )
        self.assertNotIn('N_NH4', message or '')
        reviewed = assess_incidental(
            chosen.recommendation['rows'], assessed_limits(limits, chosen.recommendation)
        )
        self.assertNotIn(
            'N_NH4',
            [
                r['symbol']
                for r in reviewed['incidentalContributions']
                if r['assessment'] == 'requires_review'
            ],
        )
        self.assertEqual(status, chosen.status)

    def test_declared_ammonium_maximum_wins_over_the_allowance(self):
        flow = plan_fertilizer_workflow(
            PACKAGED_PRODUCTS,
            PACKAGED_FORMULAS[self.TOMATO],
            {},
            5.8,
            maximum_concentrations={'N_NH4': 5},
        )
        row = self.row(flow.recommendation)
        self.assertEqual(row['maximumPpm'], 5)
        self.assertLessEqual(row['ppm'], 5 + 1e-9)
        self.assertIsNone(flow.recommendation['ammoniumLimit'])

    def test_recipes_do_not_depend_on_how_the_workflow_assesses(self):
        direct = recommend(PRODUCTS, FORMULAS[self.TOMATO], {})
        flow = plan_fertilizer_workflow(PRODUCTS, FORMULAS[self.TOMATO], {}, 5.8)
        self.assertEqual(flow.recommendation['salts'], direct['salts'])


if __name__ == '__main__':
    unittest.main()
