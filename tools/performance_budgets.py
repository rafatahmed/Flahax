#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Measure import, first-call and solver work, and compare it with agreed budgets (#347).

Run from the repository root:

    python -m tools.performance_budgets check
    python -m tools.performance_budgets time-searches --repeats 3 --output build/searches.json
    python -m tools.performance_budgets measure --output build/performance.json
    python -m tools.performance_budgets write-budgets

Counts (modules loaded, equilibrium solves, Newton iterations, and the work of one RO batch's
joint pH and recipe search and of the shipped ratio strength search) do not depend on the
machine, so ``check`` fails when one exceeds its ceiling in ``benchmarks/budgets.json``.
All commands reject failed searches before writing measurements or budgets. Timings depend on the
machine, so each is divided by a fixed pure-Python calibration loop timed in the same run; a
relative median above its budget is reported, and fails only with ``--strict-timing``. The
standard library only; compiled bytecode is created first so imports are not recompiled.
"""

import argparse
import contextlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = ROOT / 'benchmarks' / 'budgets.json'
FIXTURES = (
    'products/mixed_products',
    'phases/calcite',
    'phases/mixed_product_phases',
    'products/mixed_target_ph_nitric',
)
GRID = (5.5, 5.75, 6.0, 6.25, 6.5, 6.75, 7.0, 7.25, 7.5)
# One reverse-osmosis batch whose joint pH and recipe search reaches the refinement along a
# binding cap (#523, #524). Its counts come from a long nonlinear search, so each ceiling has
# the 10 percent slack of the Newton iteration counts; so do the ratio search's.
SEARCH = 'batch_ro_tomato_stage_2'
SEARCH_FORMULA = 'Tomato Stage.2 - first cluster (Howard Resh)'
SEARCH_ACID = 'HNO3:0.60:1.37'
# The shipped ratio strength search, run as a user runs it.
RATIO_SEARCH = 'ratio_search_steiner'
RATIO_EXAMPLE = 'examples/steiner-ratio-search.json'
INFORMATIONAL = ('first_call.modules',)
TIMED = ('import', 'first_call', 'second_call')
TIMING_SLACK = 3.0
TARGETS = {'Ca': 100.0, 'K': 150.0, 'Mg': 40.0, 'P': 40.0, 'S': 60.0, 'N': 150.0}
WATER = {'Ca': 20.0, 'Mg': 5.0, 'N_NO3': 2.0}

PROCESS_SCRIPT = """
import json, sys, time
sys.path.insert(0, {src!r})
start = time.perf_counter()
import flahax
imported = time.perf_counter()
bare = sorted(m for m in sys.modules if m.startswith('flahax.'))
salts = flahax.load_library()['salts']
flahax.recommend(salts, {targets!r}, {water!r})
first = time.perf_counter()
flahax.recommend(salts, {targets!r}, {water!r})
second = time.perf_counter()
print(json.dumps({{
    'import_ms': (imported - start) * 1000,
    'first_call_ms': (first - imported) * 1000,
    'second_call_ms': (second - first) * 1000,
    'modules_after_first_call': len(sys.modules),
    'flahax_modules_after_first_call': len([m for m in sys.modules if m.startswith('flahax.')]),
    'flahax_modules_after_import': len(bare),
}}))
"""


def bytecode_environment():
    """The child environment with bytecode writing allowed, so imports are not recompiled."""
    env = dict(os.environ)
    env.pop('PYTHONDONTWRITEBYTECODE', None)
    return env


def compile_package():
    subprocess.run(
        [sys.executable, '-m', 'compileall', '-q', str(ROOT / 'src' / 'flahax')],
        check=True,
        env=bytecode_environment(),
    )


def counted(function):
    """Wrap an aqueous solve so the calls and Newton iterations are summed."""
    state = {'solves': 0, 'iterations': 0}

    def wrapper(*args, **kwargs):
        result = function(*args, **kwargs)
        state['solves'] += 1
        state['iterations'] += result.iterations
        return result

    return wrapper, state


def measure_counts():
    """Machine-independent work: solves and Newton iterations for fixed cases."""
    sys.path.insert(0, str(ROOT / 'src'))
    sys.path.insert(0, str(ROOT))
    from benchmarks.cases import read_fixture, solve_fixture
    from flahax import aqueous_model
    from flahax.ratio_ph_refinement import warm_started

    counts = {}
    original = aqueous_model.solve
    for name in FIXTURES:
        wrapper, state = counted(original)
        aqueous_model.solve = wrapper
        try:
            solve_fixture(read_fixture(name))
        finally:
            aqueous_model.solve = original
        key = name.replace('/', '_')
        counts[f'{key}.solves'] = state['solves']
        counts[f'{key}.iterations'] = state['iterations']
    totals = read_fixture('products/mixed_products')['runtime_totals']
    cold = sum(original(totals, ph).iterations for ph in GRID)
    iterations = []

    def seeded(ph, start):
        result = original(totals, ph, start=start)
        iterations.append(result.iterations)
        return result

    solve_at = warm_started(seeded)
    for ph in GRID:
        solve_at(ph)
    counts['ph_grid.cold_iterations'] = cold
    counts['ph_grid.warm_iterations'] = sum(iterations)
    return counts


@contextlib.contextmanager
def counted_search_work():
    """Count equilibrium solves and their Newton iterations, exact charge gradients and cap
    refinements while the block runs.
    """
    sys.path.insert(0, str(ROOT / 'src'))
    from flahax import aqueous_model, joint_active_set, joint_sensitivity

    state = {'solves': 0, 'newton_iterations': 0, 'charge_gradients': 0, 'refinements': 0}
    solve = aqueous_model._solve
    gradient = joint_sensitivity._charge_gradient
    refine = joint_active_set._face_direction

    def counted_solve(*args, **kwargs):
        state['solves'] += 1
        result = solve(*args, **kwargs)
        state['newton_iterations'] += result.iterations
        return result

    def counted_gradient(*args, **kwargs):
        state['charge_gradients'] += 1
        return gradient(*args, **kwargs)

    def counted_refine(*args, **kwargs):
        state['refinements'] += 1
        return refine(*args, **kwargs)

    aqueous_model._solve = counted_solve
    joint_sensitivity._charge_gradient = counted_gradient
    joint_active_set._face_direction = counted_refine
    try:
        yield state
    finally:
        aqueous_model._solve = solve
        joint_sensitivity._charge_gradient = gradient
        joint_active_set._face_direction = refine


class SearchOutcomeError(RuntimeError):
    """The workload did not produce the result its budget measures."""


# Joint iterations are zero-based. Gradients and refinements can also be absent.
POSITIVE_COUNTS = {
    f'{SEARCH}.solves',
    f'{SEARCH}.newton_iterations',
    f'{SEARCH}.joint_evaluations',
    f'{RATIO_SEARCH}.solves',
    f'{RATIO_SEARCH}.newton_iterations',
    f'{RATIO_SEARCH}.strength_evaluations',
}


def _check_count(name, value):
    if type(value) is not int or value < 0:
        raise SearchOutcomeError(f'{name}: expected a nonnegative integer, got {value!r}')
    if name in POSITIVE_COUNTS and value == 0:
        raise SearchOutcomeError(f'{name}: expected a positive count, got 0')


def _solver_counts(workload, counts):
    metrics = ('solves', 'newton_iterations')
    if workload == SEARCH:
        metrics += ('charge_gradients', 'refinements')
    result = {}
    for metric in metrics:
        name = f'{workload}.{metric}'
        _check_count(name, counts.get(metric))
        result[name] = counts[metric]
    return result


def _require_status(workload, result, expected):
    status = result.get('status') if isinstance(result, dict) else None
    if status != expected:
        raise SearchOutcomeError(f'{workload}: expected status {expected}, got {status!r}')


def _converged_joint(summary):
    _require_status(SEARCH, summary, 'ready')
    try:
        joint = summary['ph']['selected']['joint']
    except (KeyError, TypeError) as exc:
        raise SearchOutcomeError(f'{SEARCH}: missing selected joint result') from exc
    reason = joint.get('reason') if isinstance(joint, dict) else None
    if reason != 'first_order_stationarity':
        raise SearchOutcomeError(
            f'{SEARCH}: expected joint reason first_order_stationarity, got {reason!r}'
        )
    residual = joint.get('stationarityResidual')
    if type(residual) not in (int, float) or not 0 <= residual <= 1e-7:
        raise SearchOutcomeError(
            f'{SEARCH}: expected stationarityResidual in [0, 1e-7], got {residual!r}'
        )
    _check_count(f'{SEARCH}.joint_evaluations', joint.get('evaluations'))
    _check_count(f'{SEARCH}.joint_iterations', joint.get('iterations'))
    return joint


def _verified_ratio(result):
    _require_status(RATIO_SEARCH, result, 'found')
    recipe = result.get('recipe')
    if not isinstance(recipe, dict):
        raise SearchOutcomeError(f'{RATIO_SEARCH}: missing selected recipe')
    _require_status(
        f'{RATIO_SEARCH} rounded_verification', recipe.get('rounded_verification'), 'passed'
    )
    count = result.get('evaluation_count')
    _check_count(f'{RATIO_SEARCH}.strength_evaluations', count)
    rows = result.get('evaluations')
    if not isinstance(rows, list) or len(rows) != count:
        raise SearchOutcomeError(
            f'{RATIO_SEARCH}.strength_evaluations: expected a list of {count} evaluations'
        )


def _search_inputs():
    return {
        SEARCH: dict(water='ro', formula=SEARCH_FORMULA, acid=[SEARCH_ACID]),
        RATIO_SEARCH: json.loads((ROOT / RATIO_EXAMPLE).read_text(encoding='utf-8')),
    }


def measure_search_counts(inputs=None):
    """Count one RO batch and one shipped strength search, validating both outcomes."""
    sys.path.insert(0, str(ROOT / 'src'))
    from flahax.batch_request import BatchOptions, run_batch
    from flahax.planning_cli import execute

    if inputs is None:
        inputs = _search_inputs()
    with counted_search_work() as batch:
        summary = run_batch(BatchOptions(**inputs[SEARCH]))
    joint = _converged_joint(summary)
    counts = _solver_counts(SEARCH, batch)
    counts[f'{SEARCH}.joint_evaluations'] = joint['evaluations']
    counts[f'{SEARCH}.joint_iterations'] = joint['iterations']
    with counted_search_work() as ratio:
        result = execute('ratio', inputs[RATIO_SEARCH])
    _verified_ratio(result)
    counts.update(_solver_counts(RATIO_SEARCH, ratio))
    counts[f'{RATIO_SEARCH}.strength_evaluations'] = result['evaluation_count']
    return counts


def _time_call(samples, function, *args):
    start = time.perf_counter()
    result = function(*args)
    samples.append(time.perf_counter() - start)
    return result


def time_searches(repeats):
    """Use the counted pair as warm-up, then time alternating uninstrumented calls."""
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    changes = subprocess.check_output(['git', 'status', '--porcelain', '-uno'], cwd=ROOT)
    inputs = _search_inputs()
    counts = measure_search_counts(inputs)
    from flahax.batch_request import BatchOptions, run_batch
    from flahax.planning_cli import execute

    samples = {SEARCH: [], RATIO_SEARCH: []}
    for _ in range(repeats):
        _converged_joint(_time_call(samples[SEARCH], run_batch, BatchOptions(**inputs[SEARCH])))
        _verified_ratio(_time_call(samples[RATIO_SEARCH], execute, 'ratio', inputs[RATIO_SEARCH]))

    return {
        'metadata': {
            'revision': revision,
            'tracked_changes': bool(changes),
            'python': platform.python_version(),
            'implementation': platform.python_implementation(),
            'platform': platform.platform(),
            'machine': platform.machine(),
            'processor': platform.processor(),
            'logical_cpus': os.cpu_count(),
            'warmup': 'one counted run per workload, excluded from samples',
            'order': list(samples),
            'repeats': repeats,
        },
        'inputs': inputs,
        'counts': counts,
        'timings': {
            name: {'samples_s': values, 'median_s': statistics.median(values)}
            for name, values in samples.items()
        },
    }


def run_process(repeats):
    script = PROCESS_SCRIPT.format(src=str(ROOT / 'src'), targets=TARGETS, water=WATER)
    runs = []
    for _ in range(repeats):
        done = subprocess.run(
            [sys.executable, '-c', script],
            capture_output=True,
            text=True,
            check=True,
            env=bytecode_environment(),
            timeout=120,
        )
        runs.append(json.loads(done.stdout))
    return runs


def calibration():
    """Best of five runs of a fixed pure-Python loop, in milliseconds."""
    best = math.inf
    for _ in range(5):
        start = time.perf_counter()
        total = 0.0
        for i in range(1, 200_000):
            total += math.sqrt(i) / (i + 1.5)
        best = min(best, time.perf_counter() - start)
    return best * 1000


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1)]


def measure(repeats):
    compile_package()
    runs = run_process(repeats)
    scale = calibration()
    timings = {}
    for name in TIMED:
        values = [run[f'{name}_ms'] for run in runs]
        median = statistics.median(values)
        timings[name] = {
            'median_ms': round(median, 3),
            'p90_ms': round(percentile(values, 0.9), 3),
            'relative_median': round(median / scale, 4),
        }
    counts = measure_counts()
    counts.update(measure_search_counts())
    first = runs[0]
    counts['import.flahax_modules'] = first['flahax_modules_after_import']
    counts['first_call.flahax_modules'] = first['flahax_modules_after_first_call']
    counts['first_call.modules'] = first['modules_after_first_call']
    return {
        'metadata': metadata(repeats, scale),
        'counts': counts,
        'timings': timings,
    }


def metadata(repeats, scale):
    sys.path.insert(0, str(ROOT / 'src'))
    import flahax

    return {
        'flahax': getattr(flahax, '__version__', None),
        'python': platform.python_version(),
        'implementation': platform.python_implementation(),
        'platform': platform.platform(),
        'machine': platform.machine(),
        'repeats': repeats,
        'calibration_ms': round(scale, 3),
        'bytecode_precompiled': True,
    }


def compare(measured, budgets, strict_timing=False):
    """Return (failures, warnings) of a measurement against the budgets."""
    failures, warnings = [], []
    for name, ceiling in budgets['counts'].items():
        value = measured['counts'].get(name)
        if value is None:
            failures.append(f'{name}: not measured')
            continue
        try:
            _check_count(name, value)
        except SearchOutcomeError as exc:
            failures.append(str(exc))
            continue
        if value > ceiling:
            failures.append(f'{name}: {value} exceeds the ceiling {ceiling}')
    cold = measured['counts'].get('ph_grid.cold_iterations')
    warm = measured['counts'].get('ph_grid.warm_iterations')
    limit = budgets.get('max_warm_over_cold')
    if (
        type(cold) is int
        and cold > 0
        and type(warm) is int
        and limit is not None
        and warm > limit * cold
    ):
        failures.append(f'ph_grid: warm start needs {warm} of {cold} iterations, limit {limit}')
    for name, budget in budgets.get('timings_relative_median', {}).items():
        timing = measured['timings'].get(name)
        if timing is None:
            failures.append(f'{name}: timing not measured')
        elif timing['relative_median'] > budget:
            message = f'{name}: relative median {timing["relative_median"]} exceeds {budget}'
            (failures if strict_timing else warnings).append(message)
    return failures, warnings


def count_ceiling(name, value):
    """Exact for module and solve counts; iteration and search counts get 10 percent, at
    least 2.
    """
    if name.endswith('iterations') or name.startswith((SEARCH + '.', RATIO_SEARCH + '.')):
        return value + max(2, -(-value // 10))
    return value


def budgets_from(measured):
    counts = {
        name: count_ceiling(name, value)
        for name, value in measured['counts'].items()
        if name not in INFORMATIONAL
    }
    return {
        'note': (
            'Counts are ceilings: the measured value for modules and solves (so one extra '
            'module or solve fails), the measured value plus 10 percent (at least 2) for '
            'Newton iterations, '
            'which can differ by a step between platform math libraries, and for every count '
            'of the RO batch search (batch_ro_tomato_stage_2) and the ratio strength search '
            '(ratio_search_steiner), long nonlinear searches whose path can differ slightly '
            'between Python versions. The total module count '
            'depends on the Python version and is recorded only. Timings are medians '
            'relative to a fixed calibration loop, budgeted at 3 times the measured value. '
            'Regenerate only for an intended change: '
            'python -m tools.performance_budgets write-budgets'
        ),
        'recorded_with': measured['metadata'],
        'measured_timings': measured['timings'],
        'counts': counts,
        'max_warm_over_cold': 0.6,
        'timings_relative_median': {
            name: round(value['relative_median'] * TIMING_SLACK, 4)
            for name, value in measured['timings'].items()
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('command', choices=('measure', 'check', 'write-budgets', 'time-searches'))
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--strict-timing', action='store_true')
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error('--repeats must be positive')
    try:
        measured = (
            time_searches(args.repeats)
            if args.command == 'time-searches'
            else measure(args.repeats)
        )
    except SearchOutcomeError as exc:
        print(f'FAIL: {exc}')
        return 1
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(measured, indent=1, sort_keys=True) + '\n', 'utf-8')
    if args.command in ('measure', 'time-searches'):
        print(json.dumps(measured, indent=1, sort_keys=True))
        return 0
    if args.command == 'write-budgets':
        text = json.dumps(budgets_from(measured), indent=1, sort_keys=True) + '\n'
        BUDGETS.write_text(text, encoding='utf-8', newline='\n')
        print(f'wrote {BUDGETS}')
        return 0
    failures, warnings = compare(
        measured, json.loads(BUDGETS.read_text(encoding='utf-8')), args.strict_timing
    )
    for message in warnings:
        print(f'warning: {message}')
    for message in failures:
        print(f'FAIL: {message}')
    print('performance budgets: ' + ('FAILED' if failures else 'ok'))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
