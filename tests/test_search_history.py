# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Check history provenance, verified outcomes and sample handling."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from tests.test_performance_budgets import found_ratio
from tests.test_reserve_setup_profile import small_search
from tools import search_history as history


def pair(repeats):
    names = (history.TOMATO, history.STANDARD)
    return dict(
        inputs={n: {'case': n} for n in names},
        timings={n: dict(samples_s=[7, 2, 100][:repeats]) for n in names},
        counts={f'{n}.{k}': 1 for n in names for k in history.METRICS[n]},
    )


def _reserve_result():
    result = found_ratio()
    result['recipe']['uncertainty_verification'] = dict(
        status='passed',
        required_scenarios=89,
        planned_scenarios=128,
        scenario_count=128,
        assumptions={'max_scenarios': 128},
        failed_checks=[],
    )
    result['evaluations'].append(dict(strength_mmol_l=2, status='failed'))
    result['evaluation_count'] = 2
    result['requested_strength_mmol_l'] = 1
    return result


def _warm_profile():
    return dict(
        total=dict(solves=41696, newton_iterations=325936),
        scenarios=768,
        stages={'rebuild': {'scenarios': 128}},
        result=_reserve_result(),
    )


class HistoryTests(unittest.TestCase):
    def setUp(self):
        with (
            patch.object(history, '_revision', return_value='a' * 40),
            patch.object(history.budgets, 'time_searches', pair),
        ):
            self.base = history.capture('standard', 'runner', 3)

    def test_noisy_pair_preserves_work_and_reports_ambitions_separately(self):
        candidate = deepcopy(self.base)
        candidate['revision'] = 'b' * 40
        row = candidate['results'][history.TOMATO]
        row['work']['solves'] = 5
        row['samples_s'] = [2, 3, 22]
        row['statistics'] = history.distribution(row['samples_s'])
        report = history.compare(self.base, candidate)
        tomato = report['results'][history.TOMATO]
        self.assertTrue(report['informational'])
        self.assertEqual(tomato['work_delta']['solves'], 4)
        self.assertEqual(tomato['median_delta_s'], -4)
        self.assertEqual(tomato['samples_within_ambition'], 2)
        self.assertEqual(report['results'][history.STANDARD]['ambition_s'], 8)
        self.assertIsNone(tomato['candidate']['p90_s'])
        self.assertEqual(history.distribution(list(range(10, 0, -1)))['p90_s'], 9)

    def test_reject_failed_incomplete_or_mismatched_history(self):
        for key, value in [
            ('status', 'failed'),
            ('verification', 'failed'),
            ('inputs', {'case': 1}),
            ('samples_s', [1]),
            ('samples_s', [1, True, 2]),
            ('statistics', {}),
            ('work', {}),
        ]:
            candidate = deepcopy(self.base)
            candidate['results'][history.STANDARD][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                history.compare(self.base, candidate)
        for key, value in [
            ('schema', 2),
            ('revision', ''),
            ('repeats', False),
            ('results', {}),
            ('environment', self.base['environment'] | {'runner': 'another'}),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                history.compare(self.base, self.base | {key: value})
        for count in (True, 0, -1):
            candidate = deepcopy(self.base)
            candidate['results'][history.STANDARD]['work']['solves'] = count
            with self.assertRaises(ValueError):
                history.compare(self.base, candidate)

    def test_reserve_has_its_own_warmup_counts_and_outcome_guard(self):
        warm = _warm_profile()
        with (
            patch.object(history.reserve, '_compare', return_value=warm) as profile,
            patch.object(history, '_revision', return_value='a' * 40),
            patch('flahax.planning_cli.execute', return_value=_reserve_result()) as execute,
        ):
            record = history.capture('reserve', 'runner', 3)
            profile.assert_called_once()
            self.assertEqual(execute.call_count, 3)
            self.assertEqual(record['results'][history.RESERVE]['work']['scenarios'], 768)
            legacy = deepcopy(record)
            legacy['results'][history.RESERVE]['verification'] = 'rounded_passed'
            with self.assertRaises(ValueError):
                history.compare(legacy, record)
            self.assertIsNone(
                history.compare(record, record)['results'][history.RESERVE]['ambition_s']
            )
            with self.assertRaises(ValueError):
                history.compare(self.base, record)
            execute.return_value = {'status': 'failed'}
            with self.assertRaises(history.budgets.SearchOutcomeError):
                history.capture('reserve', 'runner', 3)

    def test_real_reserve_history_checks_the_selected_plan_below_the_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'small.json'
            fixture.write_text(json.dumps(small_search()), encoding='utf-8')
            with patch.dict(history.reserve.search.EXAMPLES, reserve=str(fixture)):
                row = history._reserve(1)[history.RESERVE]
        self.assertEqual(len(row['samples_s']), 1)
        self.assertGreater(row['work']['scenarios'], 0)

    def test_bad_last_reserve_sample_invalidates_the_record(self):
        with patch.object(history.reserve, '_compare', return_value=_warm_profile()):
            for bad in (found_ratio(), _reserve_result() | {'requested_strength_mmol_l': 2}):
                with (
                    patch(
                        'flahax.planning_cli.execute',
                        side_effect=[_reserve_result(), _reserve_result(), bad],
                    ) as execute,
                    self.assertRaises(history.budgets.SearchOutcomeError),
                ):
                    history._reserve(3)
                self.assertEqual(execute.call_count, 3)

    def test_selected_reserve_must_complete_its_own_plan(self):
        for change in (
            dict(status='failed'),
            dict(status='incomplete'),
            dict(failed_checks=['insufficient_sampling_budget']),
            dict(assumptions=None),
            dict(assumptions={'max_scenarios': 127}),
            dict(assumptions={'max_scenarios': 128.0}),
            dict(required_scenarios=True),
            dict(required_scenarios=0),
            dict(required_scenarios=129),
            dict(scenario_count=127),
            dict(planned_scenarios=129, scenario_count=129),
            dict(planned_scenarios=127, scenario_count=127),
        ):
            warm = _warm_profile()
            result = warm['result']
            result['recipe']['uncertainty_verification'].update(change)
            with (
                self.subTest(change=change),
                self.assertRaises(history.budgets.SearchOutcomeError),
            ):
                history._verified_reserve(result, 128, warm)

    def test_provenance_and_repeat_guards(self):
        with patch('subprocess.check_output', return_value=' M solver'):
            with self.assertRaisesRegex(ValueError, 'clean'):
                history._revision()
        with (
            patch.object(history, '_revision', side_effect=['a', 'b']),
            patch.object(history.budgets, 'time_searches', pair),
        ):
            with self.assertRaisesRegex(ValueError, 'changed'):
                history.capture('standard', 'runner', 3)
        for bad in [True, 2, 3.5]:
            with self.assertRaises(ValueError):
                history.capture('standard', 'runner', bad)

    def test_command_preserves_history_and_rejects_missing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'sub' / 'run.json'
            args = ['history', 'record', 'standard', '--runner', 'local', '--output', str(target)]
            with (
                patch('sys.argv', args),
                patch.object(history.budgets, 'time_searches', pair),
                patch('subprocess.check_output', side_effect=['', 'a' * 40, '', 'a' * 40]),
                patch('platform.platform', return_value='test'),
                patch('platform.processor', return_value='test'),
            ):
                runpy.run_path(history.__file__, run_name='__main__')
            with (
                patch('sys.argv', args),
                patch('sys.stderr', io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                history.main()
            out = io.StringIO()
            with (
                patch('sys.argv', ['history', 'compare', str(target), str(target)]),
                redirect_stdout(out),
            ):
                history.main()
            self.assertEqual(json.loads(out.getvalue())['baseline'], 'a' * 40)
            with (
                patch('sys.argv', ['history', 'compare', str(target), 'missing.json']),
                self.assertRaises(FileNotFoundError),
            ):
                history.main()
