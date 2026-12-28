# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""A refinement along a binding cap must make real stationarity progress (#523)."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from flahax import joint_active_set, joint_solver
from flahax.batch_cli import main
from flahax.batch_request import BatchOptions, run_batch


class RefineProgressTests(unittest.TestCase):
    def test_refinement_needs_a_ten_percent_decrease(self):
        self.assertEqual(joint_solver._REFINE_DECREASE, 0.9)

    def test_plain_first_preserves_refinement_fallback_only_on_entry(self):
        trials = joint_solver._whole_mix_trials
        rising = [(0.002, 0.5), (0.007, 0.499)]
        self.assertEqual(trials(True, True, rising), (False, True))
        self.assertEqual(trials(True, False, rising), (True, False))
        self.assertEqual(trials(False, True, rising), (False,))
        # A useful first refinement with a binding zero ammonium cap
        # regressed when the rule ignored the direction of loss.
        for latest in [(0.007, 0.501), (0.007, 0.5), (0.002, 0.499), (0.001, 0.499)]:
            self.assertEqual(trials(True, True, [rising[0], latest]), (True, False))

    def test_both_steps_refused_on_entry_leave_the_ordinary_search_available(self):
        original = joint_active_set.whole_mix_trial
        refused = []

        def refuse_first_pair(*args, **kwargs):
            if len(refused) < 2:
                refused.append(kwargs['refine'])
                return None
            return original(*args, **kwargs)

        with patch.object(joint_active_set, 'whole_mix_trial', refuse_first_pair):
            summary = run_batch(
                BatchOptions(
                    formula='Tomato Stage.2 - first cluster (Howard Resh)',
                    water='ro',
                    ph=5.8,
                    acid=['HNO3:0.60:1.37'],
                )
            )
        self.assertEqual(refused, [False, True])
        self.assertEqual(summary['status'], 'ready')
        joint = summary['ph']['selected']['joint']
        self.assertEqual(joint['reason'], 'first_order_stationarity')
        self.assertLessEqual(abs(joint['chargeResidual']), joint['chargeTolerance'])

    def test_tomato_stage_two_on_ro_water_stops_refining_without_progress(self):
        # Accepting any strict decrease let 13 refinements hold the residual at 7.126e-3
        # (1,112 evaluations); one plain whole-mix step then reached 3.9e-7.
        formula = 'Tomato Stage.2 - first cluster (Howard Resh)'
        trials = []

        def observe(*args, **kwargs):
            step = original(*args, **kwargs)
            trials.append((kwargs['refine'], step is not None))
            return step

        original = joint_active_set.whole_mix_trial
        with (
            tempfile.TemporaryDirectory() as temp,
            contextlib.redirect_stdout(io.StringIO()) as stdout,
            patch.object(joint_active_set, 'whole_mix_trial', observe),
        ):
            out = Path(temp) / 'batch'
            code = main(
                [
                    '--formula',
                    formula,
                    '--water',
                    'ro',
                    '--ph',
                    '5.8',
                    '--acid',
                    'HNO3:0.60:1.37',
                    '--output',
                    str(out),
                ]
            )
            pages = {
                name: (out / name).read_text(encoding='utf-8')
                for name in ('report.html', 'batch-sheet.html')
            }
            summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(code, 0)
        self.assertEqual(summary['status'], 'ready')
        headline = 'Recipe: within accepted ranges | Preparation: not verified'
        self.assertIn(headline, stdout.getvalue())
        for filename in ('report.html', 'batch-sheet.html'):
            self.assertIn(headline, pages[filename])
        self.assertIn('candidate', summary['status_explanations'])
        basis = summary['matrix']['basis']
        self.assertFalse(basis['strict_targets_met'])
        self.assertTrue(basis['targets_met_with_ranges'])
        self.assertEqual(len(basis['accepted_by_range']), 6)
        self.assertEqual(basis['candidate_status'], 'requires_review')
        self.assertFalse(basis['joint_accepted'])
        self.assertEqual(summary['statuses']['preparation'], 'not_verified')
        self.assertEqual(summary['statuses']['physical'], 'not_validated')
        joint = summary['ph']['selected']['joint']
        self.assertEqual(joint['reason'], 'first_order_stationarity')
        self.assertLessEqual(joint['stationarityResidual'], 1e-7)
        # The failed face search used 104 evaluations before the plain
        # step. The following successful refinement is still needed.
        self.assertEqual(trials, [(False, True), (True, True)])
        self.assertLessEqual(joint['evaluations'], 120)


if __name__ == '__main__':
    unittest.main()
