# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Long calculations report progress only to a listener; results never change (#525)."""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from flahax import progress
from flahax.ratio_search import search_ratio_recipe
from tests.test_ratio_search import OPTIONS


def stub_recipe(**options):
    # Passes up to 1.3 mmol/L, so the scan finds one bracket to narrow.
    passed = options['counted_mmol_l'] < 1.3
    return {
        'rounded_verification': {
            'status': 'passed' if passed else 'failed',
            'phase_maxima': {'Hydroxylapatite': {'si': -0.1, 'ph': 6.32}},
        }
    }


class ProgressTests(unittest.TestCase):
    def test_report_without_a_listener_does_nothing(self):
        self.assertIsNone(progress.report('stage', 1, 2))

    def test_reporting_sends_reports_and_restores_the_previous_listener(self):
        outer, inner = [], []
        with progress.reporting(lambda *event: outer.append(event)):
            progress.report('a')
            with progress.reporting(lambda *event: inner.append(event)):
                progress.report('b', 1, 2)
            progress.report('c', 3)
        progress.report('d')
        self.assertEqual(outer, [('a', None, None), ('c', 3, None)])
        self.assertEqual(inner, [('b', 1, 2)])

    def test_describe(self):
        self.assertEqual(progress.describe('checking'), 'checking')
        self.assertEqual(progress.describe('step', 4), 'step 4')
        self.assertEqual(progress.describe('scenario', 3, 128), 'scenario 3/128')

    def test_line_writer_prints_each_new_stage_and_one_line_a_second(self):
        now = [0.0]
        stream = io.StringIO()
        write = progress.line_writer('ratio', stream=stream, clock=lambda: now[0])
        for stage, done, time in (
            ('scan', 1, 0.0),
            ('scan', 2, 0.5),  # too soon after the last line
            ('scan', 3, 1.0),
            ('narrow', 1, 1.2),  # a new stage prints at once
            ('narrow', 2, 1.3),
        ):
            now[0] = time
            write(stage, done, 9)
        self.assertEqual(
            stream.getvalue().splitlines(),
            ['flahax ratio: scan 1/9', 'flahax ratio: scan 3/9', 'flahax ratio: narrow 1/9'],
        )

    def test_line_writer_writes_to_standard_error_by_default(self):
        err = io.StringIO()
        with patch.object(sys, 'stderr', err):
            progress.line_writer('batch')('checking', None, None)
        self.assertEqual(err.getvalue(), 'flahax batch: checking\n')

    def test_ratio_search_reports_scan_narrowing_and_rebuild_without_changing_the_result(self):
        events = []
        args = dict(OPTIONS, strength_range=[1, 3], scan_points=5, strength_tolerance=0.1)
        with patch('flahax.ratio_search.plan_ratio_recipe', side_effect=stub_recipe):
            quiet = search_ratio_recipe(**args)
            with progress.reporting(lambda *event: events.append(event)):
                reported = search_ratio_recipe(**args)
        self.assertEqual(reported, quiet)
        stages = [stage for stage, _, _ in events]
        self.assertEqual(events[:5], [('scanning strength', i, 5) for i in range(1, 6)])
        self.assertIn(('narrowing the strength limit, step', 1, None), events)
        self.assertEqual(stages[-1], 'rebuilding the strongest recipe')


class CommandLineProgressTests(unittest.TestCase):
    def run_ratio(self, *flags):
        from flahax.__main__ import _main

        payload = dict(OPTIONS, strength_range=[1, 3], scan_points=5, strength_tolerance=0.1)
        out, err = io.StringIO(), io.StringIO()
        with (
            patch('flahax.ratio_search.plan_ratio_recipe', side_effect=stub_recipe),
            patch.object(sys, 'argv', ['flahax', 'ratio', *flags]),
            patch.object(sys, 'stdin', io.StringIO(json.dumps(payload))),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = _main()
        return code, out.getvalue(), err.getvalue()

    def test_ratio_prints_progress_to_standard_error_and_quiet_silences_it(self):
        code, out, err = self.run_ratio()
        quiet_code, quiet_out, quiet_err = self.run_ratio('--quiet')
        self.assertEqual((code, quiet_code), (0, 0))
        self.assertEqual(out, quiet_out)
        self.assertIn('flahax ratio: scanning strength 1/5\n', err)
        self.assertIn('flahax ratio: rebuilding the strongest recipe\n', err)
        self.assertEqual(quiet_err, '')

    def test_batch_prints_progress_to_standard_error_and_quiet_silences_it(self):
        from flahax.batch_cli import main

        runs = []
        with tempfile.TemporaryDirectory() as temp:
            for flags in ([], ['--quiet']):
                out, err = io.StringIO(), io.StringIO()
                folder = Path(temp) / f'batch{len(runs)}'
                arguments = ['--formula', 'Melons (Douglas Peckenpaugh)', '--water', 'ro']
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main([*arguments, '--output', str(folder), *flags])
                summary = (folder / 'summary.json').read_bytes()
                runs.append(
                    (code, out.getvalue().replace(str(folder), ''), err.getvalue(), summary)
                )
        (code, out, err, summary), (quiet_code, quiet_out, quiet_err, quiet_summary) = runs
        self.assertEqual((code, quiet_code), (0, 0))
        self.assertEqual((out, summary), (quiet_out, quiet_summary))
        self.assertIn('flahax batch: checking the chemistry of the mix\n', err)
        self.assertIn('flahax batch: pH and recipe search, iteration 1/60\n', err)
        self.assertEqual(quiet_err, '')


class MixScreenProgressTests(unittest.TestCase):
    def test_the_spinner_shows_the_stage_the_calculation_reports(self):
        from flahax.mix_tui import CALCULATING, TuiPrompts, calculate
        from tests.test_mix_tui import FakeTerm, UTF8

        prompts = TuiPrompts(FakeTerm([None] * 500), UTF8)
        seen = Event()
        shown = []
        draw = prompts._draw

        def watch(arg):
            if any('scenario 3/128' in m for m in prompts.wizard.messages):
                shown.extend(prompts.wizard.messages)
                seen.set()
            return draw(arg)

        def work():
            progress.report('uncertainty scenario', 3, 128)
            if not seen.wait(5):
                raise AssertionError('the stage was never shown')
            return 7

        with patch.object(prompts, '_draw', side_effect=watch):
            result, _ = calculate(prompts, work)
        self.assertEqual(result, 7)
        self.assertTrue(shown[0].endswith(f'{CALCULATING}: uncertainty scenario 3/128'))
        self.assertEqual(prompts.wizard.messages, [])


if __name__ == '__main__':
    unittest.main()
