# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The recipe verdict, the component statuses, the stage messages and the warnings agree.

The status matrix is the one place that decides the recipe verdict. Every other place a
status or a reason is written (``statuses``, ``stages``, ``warnings``) is derived from the
same findings, so none can say "targets missed" while the matrix finds none, or call a stage
"requires review" under a ``ready`` recipe.
"""

import unittest

from flahax.batch_request import BatchOptions, run_batch

LIMITS = [('N_NH4', 15.0), ('Na', 5.0)]
CUCUMBER = dict(water='ro', formula='Cucumber (Howard Resh)', ratio=100, ph=6.0, volume=10000.0)
CONTRADICTING = {'requires_review', 'blocked', 'infeasible', 'does_not_fit'}


def target_fit_codes(summary):
    return {f['code'] for f in summary['matrix']['cells']['target_fit']['findings']}


class StatusConsistencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ready = run_batch(BatchOptions(**CUCUMBER, limit=LIMITS))
        cls.misses = run_batch(BatchOptions(**CUCUMBER, limit=LIMITS, range_percent=0))
        cls.incidental = run_batch(
            BatchOptions(**CUCUMBER, ammonium_allowance_percent=0, trace_sodium_mg_per_l=0)
        )

    def every_summary(self):
        return (('ready', self.ready), ('misses', self.misses), ('incidental', self.incidental))

    def test_the_verdict_is_the_matrix_verdict_everywhere(self):
        for name, summary in self.every_summary():
            with self.subTest(name):
                self.assertEqual(summary['status'], summary['matrix']['recipe'])
                self.assertEqual(summary['statuses']['overall'], summary['matrix']['recipe'])

    def test_the_scenarios_cover_ready_and_both_kinds_of_review(self):
        self.assertEqual(self.ready['status'], 'ready')
        self.assertIn('target_missed', target_fit_codes(self.misses))
        self.assertEqual(target_fit_codes(self.incidental), {'incidental_no_maximum'})

    def test_a_ready_recipe_has_no_component_saying_otherwise(self):
        statuses = self.ready['statuses']
        for key in ('formulation', 'chemistry', 'phase', 'ph'):
            with self.subTest(key):
                self.assertNotIn(statuses[key], CONTRADICTING)
        if statuses['preparation'] == 'fits':
            self.assertNotIn(statuses['stock'], CONTRADICTING)

    def test_a_ready_recipe_has_no_stage_under_review(self):
        for name, stage in self.ready['stages'].items():
            with self.subTest(name):
                self.assertNotIn(stage['status'], {'requires_review', 'blocked'})

    def test_a_ready_recipe_has_no_review_warning_from_a_stage(self):
        stage_warnings = [
            w for w in self.ready['warnings'] if w.startswith(('formulation:', 'ph_adjustment:'))
        ]
        self.assertEqual(stage_warnings, [])

    def test_targets_missed_is_said_only_when_the_matrix_finds_a_miss(self):
        for name, summary in self.every_summary():
            said = [w for w in summary['warnings'] if 'targets missed' in w] + [
                s['message']
                for s in summary['stages'].values()
                if s['message'] and 'targets missed' in s['message']
            ]
            with self.subTest(name):
                self.assertEqual(bool(said), 'target_missed' in target_fit_codes(summary), said)

    def test_the_formulation_status_follows_the_target_fit_findings(self):
        for name, summary in self.every_summary():
            expected = (
                'infeasible'
                if target_fit_codes(summary) - {'incidental_no_maximum'}
                else 'feasible'
            )
            with self.subTest(name):
                self.assertEqual(summary['statuses']['formulation'], expected)

    def test_a_review_stage_gives_the_matrix_reason(self):
        for name, summary in (('misses', self.misses), ('incidental', self.incidental)):
            findings = summary['matrix']['cells']['target_fit']['findings']
            reasons = '; '.join(f['message'] for f in findings)
            with self.subTest(name):
                self.assertEqual(summary['stages']['formulation']['status'], 'requires_review')
                self.assertEqual(summary['stages']['formulation']['message'], reasons)


if __name__ == '__main__':
    unittest.main()
