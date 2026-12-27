#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Opt-in batch and ratio growth measurements in fresh processes."""

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from flahax import load_library, ratio_search
from flahax.batch_request import BatchOptions, run_batch
from flahax.planning_request import execute
from tools import performance_budgets as budgets
from tools.ratio_search_profile import EXAMPLES
from tools.search_history import _revision


def _assays(reserve, n):
    p = deepcopy(reserve)
    for k in ('scan_points', 'strength_range', 'strength_tolerance'):
        del p[k]
    p['counted_mmol_l'] = 1.2
    u = p['uncertainty']
    u.update(weighing_error_g=0, volume_error_litres=0, water_relative_error=0, water_ph_error=0)
    phys = u['physical_preparation']
    phys.update(solution_density_kg_l=[1.0001] * 2, source_water_mass_kg=[0.1] * 2)
    for k in phys['product_solvent_fractions']:
        phys['product_solvent_fractions'][k] = [0.98] * 2
    for row in u['product_element_factors'].values():
        if 'mass_fraction_bounds' in row:
            for bounds in row['mass_fraction_bounds'].values():
                bounds[0] = bounds[1]
        else:
            for bounds in row.values():
                if n > 0:
                    n -= 1
                else:
                    bounds[0] = bounds[1]
    return p


def cases():
    """Build independent requests. The one-batch and 33-point rows
    double as the shipped controls.
    """
    inputs = budgets._search_inputs()
    batch = inputs[budgets.SEARCH]
    standard = inputs[budgets.RATIO_SEARCH]
    reserve = json.loads((budgets.ROOT / EXAMPLES['reserve']).read_text(encoding='utf-8'))
    matrix = {
        'batch-1': dict(batch=batch, count=1),
        'scan-33': dict(ratio=standard),
        'reserve': dict(ratio=reserve),
    }
    salts = load_library()['salts']
    # Retain the Tomato constituents and add other records in library order.
    core = {
        'Calcium Nitrate (ag grade)',
        'Calmag',
        'Magnesium Sulfate (Heptahydrate)',
        'Potassium Monobasic Phosphate',
        'Potassium Sulfate',
        'Micro Combi Mix 1',
        'Iron EDTA',
        'Mn EDTA',
        'Copper EDTA',
        'Zn EDTA',
        'Boric Acid',
        'Sodium Molybdate (Dihydrate)',
    }
    names = [salt['name'] for salt in salts]
    if not core.issubset(names) or len(set(names)) < 30:
        raise ValueError('Tomato catalogue changed')
    rest = [name for name in names if name not in core]
    for size in (21, 25, 30):
        included = core.union(rest[: size - len(core)])
        matrix[f'catalogue-{size}'] = dict(
            batch=batch, count=1, products=[s for s in salts if s['name'] in included]
        )
    for count in (2, 4):
        matrix[f'batch-{count}'] = dict(batch=batch, count=count)
    for scan in (9, 65):
        matrix[f'scan-{scan}'] = dict(ratio=dict(standard, scan_points=scan))
    for n in (1, 3, 6):
        matrix[f'assay-{n}'] = dict(ratio=_assays(reserve, n))
    limited = _assays(reserve, 6)
    limited['uncertainty']['max_scenarios'] = 1
    matrix['budget-1'] = dict(ratio=limited, reject=True)
    return {key: deepcopy(value) for key, value in matrix.items()}


def run(case):
    """Run prepared inputs, retaining all batch responses until return."""
    if 'batch' in case:
        return [run_batch(BatchOptions(**case['batch'])) for _ in range(case['count'])]
    return execute('ratio', case['ratio'])


def _windows_memory():
    import ctypes

    # PROCESS_MEMORY_COUNTERS starts with two DWORDs followed by
    # eight SIZE_T fields, the first being PeakWorkingSetSize.
    class Counters(ctypes.Structure):
        _fields_ = [
            ('size', ctypes.c_uint32),
            ('faults', ctypes.c_uint32),
            ('values', ctypes.c_size_t * 8),
        ]

    counters = Counters()
    if not ctypes.windll.kernel32.K32GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)
    ):
        raise ctypes.WinError()
    return counters.values[0], counters.values[1]


def _peak():
    if sys.platform == 'win32':
        return _windows_memory()[0]
    import resource

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == 'darwin' else rss * 1024


def _digest(result):
    return hashlib.sha256(json.dumps(result, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _sample(case):
    start = perf_counter()
    result = run(case)
    elapsed = perf_counter() - start
    peak = _peak()
    return dict(seconds=elapsed, peak_bytes=peak, digest=_digest(result))


def _scenarios(check, reject):
    required = check['required_scenarios']
    planned = check['planned_scenarios']
    completed = check['scenario_count']
    cap = check['assumptions']['max_scenarios']
    if reject:
        valid = (
            check['status'] == 'incomplete'
            and check['failed_checks'] == ['insufficient_sampling_budget']
            and completed == 0
            and planned == required > cap
        )
    else:
        valid = (
            check['status'] in ('passed', 'failed') and 0 < required <= planned == completed <= cap
        )
    if not valid:
        raise ValueError('Unexpected scenario coverage')
    return dict(
        dimensions=len(check['dimensions']),
        required=required,
        planned=planned,
        completed=completed,
        cap=cap,
        status=check['status'],
        failed_checks=check['failed_checks'],
    )


def _reference(case):
    scenarios = []
    plan = ratio_search.plan_ratio_recipe

    def observe(**kwargs):
        recipe = plan(**kwargs)
        if recipe['rounded_verification']['status'] == 'passed':
            scenarios.append(_scenarios(recipe['uncertainty_verification'], False))
        return recipe

    with budgets.counted_search_work() as work:
        if 'batch' in case:
            result = run(case)
            joints = [budgets._converged_joint(row) for row in result]
            work['joint_evaluations'] = sum(j['evaluations'] for j in joints)
            status = 'ready'
        elif 'strength_range' in case['ratio']:
            if 'uncertainty' in case['ratio']:
                with patch.object(ratio_search, 'plan_ratio_recipe', observe):
                    result = run(case)
                check = result['recipe']['uncertainty_verification']
                budgets._require_status('reserve', check, 'passed')
                if not scenarios or scenarios[-1] != _scenarios(check, False):
                    raise ValueError('Missing reserve rebuild')
            else:
                result = run(case)
            budgets._verified_ratio(result)
            work['strength_evaluations'] = result['evaluation_count']
            status = 'found'
        else:
            result = run(case)
            budgets._require_status('nominal', result['rounded_verification'], 'passed')
            check = result['uncertainty_verification']
            scenarios.append(_scenarios(check, case.get('reject', False)))
            status = 'incomplete' if case.get('reject') else 'passed'
            budgets._require_status('assay', check, status)
    budgets._solver_counts(budgets.SEARCH if 'batch' in case else budgets.RATIO_SEARCH, work)
    return dict(status=status, work=work, scenarios=scenarios, digest=_digest(result))


def measure(case, repeats):
    if type(repeats) is not int or repeats < 1:
        raise ValueError('Expected positive repeats')
    case = deepcopy(case)
    samples = []
    with TemporaryDirectory() as folder:
        if 'products' in case:
            path = Path(folder) / 'products.json'
            path.write_text(json.dumps(case.pop('products')), encoding='utf-8')
            case['batch']['products'] = str(path)
        reference = _reference(case)
        for _ in range(repeats):
            output = subprocess.check_output(
                [sys.executable, '-m', 'tools.workload_growth', '--sample'],
                input=json.dumps(case).encode(),
            )
            sample = json.loads(output)
            if (
                sample.pop('digest') != reference['digest']
                or sample['peak_bytes'] <= 0
                or not math.isfinite(sample['seconds'])
                or sample['seconds'] <= 0
            ):
                raise ValueError('Invalid sample or changed result')
            samples.append(sample)
    return dict(reference, samples=samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sample', action='store_true', help=argparse.SUPPRESS)
    mode.add_argument('--output', type=Path)
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--case', action='append', help='repeat to select rows, default all')
    args = parser.parse_args()
    if args.sample:
        print(json.dumps(_sample(json.load(sys.stdin))))
        return
    matrix = cases()
    if args.output.exists() or not set(args.case or ()).issubset(matrix):
        parser.error('Choose a new output path and valid case names')
    report = dict(
        revision=_revision(),
        python=sys.version,
        platform=platform.platform(),
        processor=platform.processor(),
        cpus=os.cpu_count(),
        peak_method='PeakWorkingSetSize' if sys.platform == 'win32' else 'ru_maxrss',
        results={},
        rejected={},
    )
    for name in dict.fromkeys(args.case or matrix):
        case = matrix[name]
        row = measure(case, args.repeats)
        group = 'rejected' if case.get('reject') else 'results'
        report[group][name] = row
        print(name, row['status'], row['work'], row['samples'], flush=True)
    if _revision() != report['revision']:
        raise ValueError('Checkout changed during measurement')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == '__main__':
    main()
