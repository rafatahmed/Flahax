# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Work counts stay inside the agreed performance budgets (#347).

Counts (modules loaded, equilibrium solves, Newton iterations) do not depend on the machine, so
they are checked on every run. Timings are machine-dependent and are checked with
``python -m tools.performance_budgets check``, not here.
"""

import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from tools import performance_budgets as pb


def measurement(counts=None, relative=0.5):
    timings = {
        name: {'median_ms': 1.0, 'p90_ms': 2.0, 'relative_median': relative} for name in pb.TIMED
    }
    return {'metadata': {'python': 'test'}, 'counts': counts or {}, 'timings': timings}


def run_main(arguments):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pb.main(arguments)
    return code, out.getvalue()


def ready_batch(**changes):
    joint = dict(
        reason='first_order_stationarity', stationarityResidual=1e-7, evaluations=1, iterations=1
    )
    joint.update(changes)
    return {'status': 'ready', 'ph': {'selected': {'joint': joint}}}


def found_ratio():
    return {
        'status': 'found',
        'recipe': {'rounded_verification': {'status': 'passed'}},
        'evaluation_count': 1,
        'evaluations': [{'strength_mmol_l': 1, 'status': 'passed'}],
    }


def with_solve(*results):
    """Exercise the real counter without running a full search."""
    responses = iter(results)

    def run(*args):
        from flahax import aqueous_model

        aqueous_model.solve({}, 7.0)
        return next(responses)

    return run


class PerformanceBudgetTests(unittest.TestCase):
    def test_work_counts_stay_inside_their_ceilings(self):
        budgets = json.loads(pb.BUDGETS.read_text(encoding='utf-8'))
        counts = pb.measure_counts()
        counts.update(pb.measure_search_counts())
        # Preserve per-platform observations in the CI worker logs.
        print('Tomato work:', {k: v for k, v in counts.items() if k.startswith(pb.SEARCH + '.')})
        first = pb.run_process(1)[0]
        counts['import.flahax_modules'] = first['flahax_modules_after_import']
        counts['first_call.flahax_modules'] = first['flahax_modules_after_first_call']
        failures, _ = pb.compare(
            {'counts': counts, 'timings': {}}, {**budgets, 'timings_relative_median': {}}
        )
        self.assertEqual(failures, [])

    def test_tomato_budget_rejects_pre_603_work(self):
        old = dict(
            joint_iterations=14,
            joint_evaluations=180,
            charge_gradients=103,
            solves=330,
            newton_iterations=3858,
            refinements=2,
        )
        counts = {f'{pb.SEARCH}.{name}': value for name, value in old.items()}
        ceilings = json.loads(pb.BUDGETS.read_text(encoding='utf-8'))['counts']
        failures, _ = pb.compare(
            {'counts': counts}, {'counts': {name: ceilings[name] for name in counts}}
        )
        for metric in ('joint_evaluations', 'charge_gradients', 'solves', 'newton_iterations'):
            self.assertTrue(any(f'{pb.SEARCH}.{metric}:' in error for error in failures), failures)

    def test_a_count_over_its_ceiling_fails(self):
        budgets = {'counts': {'a': 10}}
        self.assertEqual(pb.compare({'counts': {'a': 10}, 'timings': {}}, budgets)[0], [])
        failures, _ = pb.compare({'counts': {'a': 11}, 'timings': {}}, budgets)
        self.assertEqual(len(failures), 1)
        failures, _ = pb.compare({'counts': {}, 'timings': {}}, budgets)
        self.assertEqual(failures, ['a: not measured'])

    def test_comparison_rejects_invalid_counts_below_the_ceiling(self):
        for name in (
            f'{pb.SEARCH}.solves',
            f'{pb.SEARCH}.newton_iterations',
            f'{pb.SEARCH}.joint_evaluations',
            f'{pb.RATIO_SEARCH}.solves',
            f'{pb.RATIO_SEARCH}.newton_iterations',
            f'{pb.RATIO_SEARCH}.strength_evaluations',
        ):
            for value in (False, True, -1, 0, 1.0, '1', None):
                with self.subTest(name=name, value=value):
                    failures, _ = pb.compare(measurement({name: value}), {'counts': {name: 5}})
                    self.assertEqual(len(failures), 1)
                    self.assertIn(name, failures[0])

    def test_a_warm_start_that_saves_too_little_fails(self):
        budgets = {'counts': {}, 'max_warm_over_cold': 0.6}
        saved = {'ph_grid.cold_iterations': 100, 'ph_grid.warm_iterations': 60}
        self.assertEqual(pb.compare({'counts': saved, 'timings': {}}, budgets)[0], [])
        wasted = {'ph_grid.cold_iterations': 100, 'ph_grid.warm_iterations': 61}
        self.assertEqual(len(pb.compare({'counts': wasted, 'timings': {}}, budgets)[0]), 1)

    def test_invalid_grid_count_fails_before_ratio_arithmetic(self):
        for name in ('ph_grid.warm_iterations', 'ph_grid.cold_iterations'):
            counts = {'ph_grid.warm_iterations': 2, 'ph_grid.cold_iterations': 5}
            failures, _ = pb.compare(
                measurement(counts | {name: 'bad'}), {'counts': counts, 'max_warm_over_cold': 0.6}
            )
            self.assertEqual(len(failures), 1)
            self.assertIn(name, failures[0])

    def test_a_slow_timing_warns_and_fails_only_when_strict(self):
        budgets = {'counts': {}, 'timings_relative_median': {'first_call': 3.0}}
        slow = {'counts': {}, 'timings': {'first_call': {'relative_median': 4.0}}}
        failures, warnings = pb.compare(slow, budgets)
        self.assertEqual((failures, len(warnings)), ([], 1))
        failures, warnings = pb.compare(slow, budgets, strict_timing=True)
        self.assertEqual((len(failures), warnings), (1, []))
        failures, _ = pb.compare({'counts': {}, 'timings': {}}, budgets)
        self.assertEqual(failures, ['first_call: timing not measured'])

    def test_ceilings_are_exact_for_modules_and_solves_and_loose_for_iterations(self):
        self.assertEqual(pb.count_ceiling('import.flahax_modules', 0), 0)
        self.assertEqual(pb.count_ceiling('a.solves', 9), 9)
        self.assertEqual(pb.count_ceiling('a.iterations', 10), 12)
        self.assertEqual(pb.count_ceiling('a.iterations', 200), 220)

    def test_budgets_are_written_from_a_measurement_and_pass_it(self):
        counts = {'a.iterations': 100, 'a.solves': 3, 'first_call.modules': 111}
        measured = measurement(counts)
        budgets = pb.budgets_from(measured)
        self.assertEqual(budgets['counts'], {'a.iterations': 110, 'a.solves': 3})
        self.assertEqual(pb.compare(measured, budgets), ([], []))

    def test_percentile_and_environment(self):
        self.assertEqual(pb.percentile([5, 1, 3], 0.9), 5)
        self.assertEqual(pb.percentile([7], 0.9), 7)
        # Restoring all of os.environ can drop empty values on Windows.
        source = {'PYTHONDONTWRITEBYTECODE': '1', 'GIT_CONFIG_VALUE_0': ''}
        with patch.object(os, 'environ', source):
            child = pb.bytecode_environment()
        self.assertNotIn('PYTHONDONTWRITEBYTECODE', child)
        self.assertEqual(child['GIT_CONFIG_VALUE_0'], '')
        self.assertEqual(source['PYTHONDONTWRITEBYTECODE'], '1')
        self.assertGreater(pb.calibration(), 0)

    def test_search_counts_cover_an_ro_batch_and_the_ratio_search(self):
        budgets = json.loads(pb.BUDGETS.read_text(encoding='utf-8'))['counts']
        for name in (
            'solves',
            'newton_iterations',
            'charge_gradients',
            'refinements',
            'joint_evaluations',
            'joint_iterations',
        ):
            self.assertIn(f'{pb.SEARCH}.{name}', budgets)
        for name in ('solves', 'newton_iterations', 'strength_evaluations'):
            self.assertIn(f'{pb.RATIO_SEARCH}.{name}', budgets)
        # A search count gets 10 percent, at least 2, like Newton iterations (#524).
        self.assertEqual(pb.count_ceiling(f'{pb.SEARCH}.solves', 330), 363)
        self.assertEqual(pb.count_ceiling(f'{pb.SEARCH}.refinements', 2), 4)
        self.assertEqual(pb.count_ceiling(f'{pb.RATIO_SEARCH}.solves', 3905), 4296)

    def test_invalid_batch_stops_before_the_ratio_search(self):
        for summary, reason in (
            (None, 'status'),
            ({'status': 'blocked'}, 'blocked'),
            ({'status': 'ready', 'ph': {'selected': None}}, 'joint'),
            (ready_batch(reason='iteration_limit'), 'iteration_limit'),
            (ready_batch(stationarityResidual=None), 'stationarityResidual'),
            (ready_batch(stationarityResidual=1e-6), 'stationarityResidual'),
            (ready_batch(stationarityResidual=float('nan')), 'stationarityResidual'),
            (ready_batch(evaluations=0), 'joint_evaluations'),
        ):
            with (
                self.subTest(summary=summary),
                patch('flahax.batch_request.run_batch', return_value=summary),
                patch('flahax.planning_cli.execute') as execute,
            ):
                with self.assertRaisesRegex(RuntimeError, f'{pb.SEARCH}.*{reason}'):
                    pb.measure_search_counts()
                execute.assert_not_called()

    def test_invalid_ratio_cannot_pass_with_low_counts(self):
        for result, reason in (
            (None, 'status'),
            ({'status': 'incomplete', 'evaluation_count': 1}, 'incomplete'),
            ({'status': 'found', 'recipe': None}, 'recipe'),
            ({'status': 'found', 'recipe': {}}, 'rounded_verification'),
            (found_ratio() | {'evaluation_count': 0, 'evaluations': []}, 'strength_evaluations'),
            (
                {'status': 'found', 'recipe': {'rounded_verification': {'status': 'failed'}}},
                'failed',
            ),
        ):
            with (
                self.subTest(result=result),
                patch('flahax.batch_request.run_batch', side_effect=with_solve(ready_batch())),
                patch('flahax.planning_cli.execute', return_value=result),
                self.assertRaisesRegex(RuntimeError, f'{pb.RATIO_SEARCH}.*{reason}'),
            ):
                pb.measure_search_counts()

    def test_search_metadata_requires_integer_counts_and_matching_evaluations(self):
        for field in ('evaluations', 'iterations', 'evaluation_count'):
            for value in (True, -1, 1.0, '1', None):
                batch, ratio = ready_batch(), found_ratio()
                if field == 'evaluation_count':
                    source, name = ratio, f'{pb.RATIO_SEARCH}.strength_evaluations'
                else:
                    source = batch['ph']['selected']['joint']
                    name = f'{pb.SEARCH}.joint_{field}'
                if value is None:
                    del source[field]
                else:
                    source[field] = value
                with (
                    self.subTest(field=field, value=value),
                    patch('flahax.batch_request.run_batch', side_effect=with_solve(batch)),
                    patch('flahax.planning_cli.execute', side_effect=with_solve(ratio)),
                    self.assertRaisesRegex(pb.SearchOutcomeError, name),
                ):
                    pb.measure_search_counts()

    def test_evaluation_count_must_match_a_list(self):
        for rows in (None, [], [{}, {}], 'x'):
            with (
                self.subTest(rows=rows),
                self.assertRaisesRegex(pb.SearchOutcomeError, f'{pb.RATIO_SEARCH}.*evaluations'),
            ):
                pb._verified_ratio(found_ratio() | {'evaluations': rows})

    def test_search_counting_restores_the_solver_after_an_error(self):
        from flahax import aqueous_model, joint_active_set, joint_sensitivity

        originals = (
            aqueous_model._solve,
            joint_sensitivity._charge_gradient,
            joint_active_set._face_direction,
        )
        with self.assertRaises(RuntimeError):
            with pb.counted_search_work():
                raise RuntimeError('injected')
        self.assertEqual(
            (
                aqueous_model._solve,
                joint_sensitivity._charge_gradient,
                joint_active_set._face_direction,
            ),
            originals,
        )

    def test_a_real_measurement_has_counts_timings_and_metadata(self):
        # The searches themselves are measured once, in the count test above.
        with patch.object(pb, 'measure_search_counts', return_value={'search.solves': 1}):
            measured = pb.measure(1)
        self.assertEqual(measured['counts']['search.solves'], 1)
        self.assertEqual(measured['counts']['import.flahax_modules'], 0)
        self.assertEqual(sorted(measured['timings']), sorted(pb.TIMED))
        self.assertEqual(measured['metadata']['repeats'], 1)
        self.assertTrue(measured['metadata']['bytecode_precompiled'])

    def test_running_the_file_as_a_script_measures_and_exits_cleanly(self):
        # The script run uses stand-ins for the two searches, which the count test measures.
        with (
            patch('sys.argv', ['performance_budgets', 'measure', '--repeats', '1']),
            patch(
                'flahax.batch_request.run_batch', side_effect=with_solve(ready_batch())
            ) as batch,
            patch('flahax.planning_cli.execute', side_effect=with_solve(found_ratio())) as ratio,
        ):
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    runpy.run_path(pb.__file__, run_name='__main__')
        self.assertEqual(raised.exception.code, 0)
        batch.assert_called_once()
        ratio.assert_called_once_with(
            'ratio', json.loads((pb.ROOT / pb.RATIO_EXAMPLE).read_text('utf-8'))
        )


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.budgets = self.folder / 'budgets.json'
        patcher = patch.object(pb, 'BUDGETS', self.budgets)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_with(self, measured, arguments):
        with patch.object(pb, 'measure', return_value=measured):
            return run_main(arguments)

    def test_disconnected_solver_fails_before_publishing_counts_or_timings(self):
        target = self.folder / 'report.json'
        for command in ('check', 'time-searches'):
            for workload in (pb.SEARCH, pb.RATIO_SEARCH):
                batch, ratio = ready_batch(), found_ratio()
                with (
                    self.subTest(command=command, workload=workload),
                    patch.object(pb, 'subprocess'),
                    patch.object(pb, 'compile_package'),
                    patch.object(
                        pb, 'run_process', return_value=[{f'{k}_ms': 1 for k in pb.TIMED}]
                    ),
                    patch.object(pb, 'calibration', return_value=1),
                    patch.object(pb, 'measure_counts', return_value={}),
                    patch('flahax.batch_request.run_batch', return_value=batch) as run,
                    patch('flahax.planning_cli.execute', return_value=ratio) as execute,
                ):
                    if workload == pb.RATIO_SEARCH:
                        run.side_effect = with_solve(batch)
                    code, text = run_main([command, '--output', str(target)])
                    self.assertEqual(code, 1)
                    self.assertIn(f'{workload}.solves', text)
                    self.assertFalse(target.exists())
                    run.assert_called_once()
                    self.assertEqual(execute.call_count, 1 if workload == pb.RATIO_SEARCH else 0)

    def test_search_timings_exclude_the_counted_warmup(self):
        from flahax import aqueous_model

        original = aqueous_model._solve
        calls = []

        def batch(options):
            calls.append((pb.SEARCH, aqueous_model._solve is original))
            self.assertEqual(options.formula, pb.SEARCH_FORMULA)
            self.assertEqual(options.water, 'ro')
            self.assertEqual(options.acid, [pb.SEARCH_ACID])
            aqueous_model.solve({}, 7.0)
            return ready_batch(iterations=0)

        def ratio(command, payload):
            calls.append((pb.RATIO_SEARCH, aqueous_model._solve is original))
            self.assertEqual(command, 'ratio')
            self.assertEqual(payload, json.loads((pb.ROOT / pb.RATIO_EXAMPLE).read_text('utf-8')))
            aqueous_model.solve({}, 7.0)
            return found_ratio()

        with (
            patch('flahax.batch_request.run_batch', side_effect=batch),
            patch('flahax.planning_cli.execute', side_effect=ratio),
            patch.object(pb, 'measure') as routine,
            patch.object(pb, 'time') as clock,
            patch.object(pb, 'subprocess') as processes,
        ):
            clock.perf_counter.side_effect = [0, 1, 2, 6, 7, 10, 11, 13]
            processes.check_output.side_effect = ['abcdef\n', b'']
            target = self.folder / 'timings.json'
            code, text = run_main(['time-searches', '--repeats', '2', '--output', str(target)])
        self.assertEqual(json.loads(target.read_text('utf-8')), json.loads(text))
        self.assertEqual(code, 0)
        routine.assert_not_called()
        self.assertEqual(
            calls,
            [
                (name, timed)
                for timed in (False, True, True)
                for name in (pb.SEARCH, pb.RATIO_SEARCH)
            ],
        )
        report = json.loads(text)
        self.assertEqual(report['counts'][f'{pb.SEARCH}.joint_evaluations'], 1)
        self.assertEqual(report['counts'][f'{pb.SEARCH}.joint_iterations'], 0)
        self.assertEqual(report['counts'][f'{pb.SEARCH}.refinements'], 0)
        self.assertEqual(report['counts'][f'{pb.RATIO_SEARCH}.strength_evaluations'], 1)
        self.assertEqual(report['timings'][pb.SEARCH], {'samples_s': [1, 3], 'median_s': 2})
        self.assertEqual(report['timings'][pb.RATIO_SEARCH], {'samples_s': [4, 2], 'median_s': 3})
        self.assertEqual(report['metadata']['repeats'], 2)
        self.assertEqual(report['metadata']['revision'], 'abcdef')
        self.assertFalse(report['metadata']['tracked_changes'])
        self.assertEqual(report['inputs'][pb.SEARCH]['formula'], pb.SEARCH_FORMULA)
        self.assertEqual(report['inputs'][pb.RATIO_SEARCH]['strength_range'], [1, 30])

    def test_failed_timed_samples_are_rejected_after_a_successful_warmup(self):
        for workload, batch, ratio in (
            (pb.SEARCH, {'status': 'blocked'}, found_ratio()),
            (pb.RATIO_SEARCH, ready_batch(), {'status': 'found', 'recipe': None}),
            (pb.SEARCH, ready_batch(evaluations=False), found_ratio()),
            (pb.RATIO_SEARCH, ready_batch(), found_ratio() | {'evaluations': []}),
        ):
            with (
                self.subTest(workload=workload),
                patch.object(pb, 'subprocess'),
                patch(
                    'flahax.batch_request.run_batch', side_effect=with_solve(ready_batch(), batch)
                ) as run,
                patch(
                    'flahax.planning_cli.execute', side_effect=with_solve(found_ratio(), ratio)
                ) as execute,
            ):
                code, text = run_main(['time-searches', '--repeats', '1'])
                self.assertEqual(code, 1)
                self.assertIn(workload, text)
                self.assertEqual(run.call_count, 2)
                self.assertEqual(execute.call_count, 2 if workload == pb.RATIO_SEARCH else 1)

    def test_empty_timing_sample_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            run_main(['time-searches', '--repeats', '0'])
        self.assertEqual(raised.exception.code, 2)

    def test_invalid_search_leaves_measurements_and_budgets_untouched(self):
        target = self.folder / 'result.json'
        self.budgets.write_bytes(b'original')
        for command in ('measure', 'check', 'write-budgets'):
            with (
                self.subTest(command=command),
                patch.object(
                    pb, 'measure', side_effect=pb.SearchOutcomeError('ratio: incomplete')
                ),
            ):
                code, text = run_main([command, '--output', str(target)])
                self.assertEqual(code, 1)
                self.assertIn('FAIL: ratio: incomplete', text)
                self.assertFalse(target.exists())
                self.assertEqual(self.budgets.read_bytes(), b'original')

    def test_measure_prints_and_can_write_a_file(self):
        measured = measurement({'a.solves': 1})
        code, text = self.run_with(measured, ['measure'])
        self.assertEqual((code, json.loads(text)['counts']), (0, {'a.solves': 1}))
        target = self.folder / 'deeper' / 'out.json'
        self.run_with(measured, ['measure', '--output', str(target)])
        self.assertEqual(json.loads(target.read_text(encoding='utf-8')), measured)

    def test_write_budgets_then_check_passes(self):
        measured = measurement({'a.solves': 1, 'a.iterations': 50})
        code, text = self.run_with(measured, ['write-budgets'])
        self.assertEqual(code, 0)
        self.assertIn('wrote', text)
        self.assertNotIn(b'\r', self.budgets.read_bytes())
        code, text = self.run_with(measured, ['check'])
        self.assertEqual(code, 0)
        self.assertIn('performance budgets: ok', text)

    def test_check_fails_on_a_count_and_warns_on_a_timing(self):
        self.run_with(measurement({'a.solves': 1}), ['write-budgets'])
        code, text = self.run_with(measurement({'a.solves': 2}), ['check'])
        self.assertEqual(code, 1)
        self.assertIn('FAIL: a.solves: 2 exceeds the ceiling 1', text)
        slow = measurement({'a.solves': 1}, relative=50)
        code, text = self.run_with(slow, ['check'])
        self.assertEqual(code, 0)
        self.assertIn('warning: first_call', text)
        code, _ = self.run_with(slow, ['check', '--strict-timing'])
        self.assertEqual(code, 1)


if __name__ == '__main__':
    unittest.main()
