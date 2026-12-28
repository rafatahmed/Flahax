#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Record and compare verified search samples on matching runners."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess

from tools import performance_budgets as budgets
from tools import reserve_setup_profile as reserve

TOMATO = budgets.SEARCH
STANDARD = budgets.RATIO_SEARCH
RESERVE = 'steiner_nutrient_reserve'
AMBITIONS = {TOMATO: 3, STANDARD: 8}
METRICS = {
    TOMATO: (
        'solves',
        'newton_iterations',
        'joint_evaluations',
        'joint_iterations',
        'charge_gradients',
        'refinements',
    ),
    STANDARD: ('solves', 'newton_iterations', 'strength_evaluations'),
    RESERVE: ('solves', 'newton_iterations', 'scenarios'),
}
OUTCOMES = {
    TOMATO: ('ready', 'first_order_stationarity'),
    STANDARD: ('found', 'rounded_passed'),
    RESERVE: ('found', 'reserve_rebuild_passed'),
}


def _revision():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=budgets.ROOT, text=True).strip()

    if git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('History requires a clean checkout')
    return git('rev-parse', 'HEAD')


def _verified_reserve(result, cap, warm):
    """Check the selected rebuild outside the timed interval."""
    budgets._verified_ratio(result)
    check = result['recipe'].get('uncertainty_verification')
    budgets._require_status(RESERVE, check, 'passed')
    required = check.get('required_scenarios')
    planned = check.get('planned_scenarios')
    completed = check.get('scenario_count')
    assumptions = check.get('assumptions')
    if (
        not isinstance(assumptions, dict)
        or assumptions.get('max_scenarios') != cap
        or check.get('failed_checks') != []
        or any(
            type(n) is not int
            for n in (required, planned, completed, assumptions['max_scenarios'])
        )
        or not 0 < required <= planned == completed <= cap
        or completed != warm['stages']['rebuild']['scenarios']
    ):
        raise budgets.SearchOutcomeError('Incomplete reserve scenario coverage')
    if result != warm['result']:
        raise budgets.SearchOutcomeError('Timed reserve result differs from the verified rebuild')


def _reserve(repeats):
    from flahax.planning_cli import execute

    path = budgets.ROOT / reserve.search.EXAMPLES['reserve']
    payload = json.loads(path.read_text(encoding='utf-8'))
    # The warm-up verifies complete ordinary/profiled equality (#575).
    warm = reserve._compare(deepcopy(payload), include_result=True)
    samples = []
    for _ in range(repeats):
        result = budgets._time_call(samples, execute, 'ratio', deepcopy(payload))
        _verified_reserve(result, payload['uncertainty']['max_scenarios'], warm)
    return {
        RESERVE: dict(
            inputs=payload,
            work=dict(warm['total'], scenarios=warm['scenarios']),
            samples_s=samples,
        )
    }


def _standard(repeats):
    report = budgets.time_searches(repeats)
    return {
        name: dict(
            inputs=report['inputs'][name],
            work={k: report['counts'][f'{name}.{k}'] for k in METRICS[name]},
            samples_s=report['timings'][name]['samples_s'],
        )
        for name in (TOMATO, STANDARD)
    }


def distribution(samples):
    if any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in samples):
        raise ValueError('Expected finite positive seconds')
    n = len(samples)
    return dict(
        median_s=statistics.median(samples),
        min_s=min(samples),
        max_s=max(samples),
        p90_s=sorted(samples)[math.ceil(0.9 * n) - 1] if n >= 10 else None,
    )


def capture(series, runner, repeats):
    if type(repeats) is not int or repeats < 3 or not runner.strip():
        raise ValueError('Supply a runner identity and at least three samples')
    revision = _revision()
    results = {'standard': _standard, 'reserve': _reserve}[series](repeats)
    if _revision() != revision:
        raise ValueError('Revision changed during measurement')
    for name, row in results.items():
        status, verification = OUTCOMES[name]
        row.update(
            status=status, verification=verification, statistics=distribution(row['samples_s'])
        )
    return dict(
        schema=1,
        revision=revision,
        recorded_utc=datetime.now(timezone.utc).isoformat(),
        environment=dict(
            runner=runner,
            implementation=platform.python_implementation(),
            python=platform.python_version(),
            platform=platform.platform(),
            machine=platform.machine(),
            processor=platform.processor(),
            cpus=os.cpu_count(),
        ),
        series=series,
        repeats=repeats,
        results=results,
    )


def validate(record):
    env = record['environment']
    repeats = record['repeats']
    names = {'standard': {TOMATO, STANDARD}, 'reserve': {RESERVE}}[record['series']]
    if (
        type(record['schema']) is not int
        or record['schema'] != 1
        or not re.fullmatch('[0-9a-f]{40}', record['revision'])
        or not record['recorded_utc']
        or not env['runner'].strip()
        or not all(env[k] for k in ('implementation', 'python', 'platform', 'machine', 'cpus'))
        or 'processor' not in env
        or type(repeats) is not int
        or repeats < 3
        or set(record['results']) != names
    ):
        raise ValueError('Invalid history metadata or workload set')
    for name, row in record['results'].items():
        if (
            (row['status'], row['verification']) != OUTCOMES[name]
            or not row['inputs']
            or len(row['samples_s']) != repeats
            or row['statistics'] != distribution(row['samples_s'])
            or set(row['work']) != set(METRICS[name])
        ):
            raise ValueError(f'Incomplete or unsuccessful history for {name}')
        for key, value in row['work'].items():
            if (
                type(value) is not int
                or value < 0
                or (
                    not value
                    and key not in ('joint_iterations', 'charge_gradients', 'refinements')
                )
            ):
                raise ValueError(f'Invalid work count for {name}.{key}')


def compare(baseline, candidate):
    for record in (baseline, candidate):
        validate(record)
    if any(baseline[k] != candidate[k] for k in ('series', 'environment', 'repeats')):
        raise ValueError('Incompatible series, environment or sample count')
    differences = {}
    for name, old in baseline['results'].items():
        new = candidate['results'][name]
        if new['inputs'] != old['inputs']:
            raise ValueError(f'Changed inputs for {name}')
        a, b = old['statistics'], new['statistics']
        differences[name] = dict(
            work_delta={k: new['work'][k] - v for k, v in old['work'].items()},
            baseline=a,
            candidate=b,
            median_delta_s=b['median_s'] - a['median_s'],
            ambition_s=AMBITIONS.get(name),
            samples_within_ambition=sum(s <= AMBITIONS[name] for s in new['samples_s'])
            if name in AMBITIONS
            else None,
        )
    return dict(
        baseline=baseline['revision'],
        candidate=candidate['revision'],
        repeats=candidate['repeats'],
        informational=True,
        results=differences,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    record = commands.add_parser('record')
    record.add_argument('series', choices=['standard', 'reserve'])
    record.add_argument('--runner', required=True)
    record.add_argument('--repeats', type=int, default=3)
    record.add_argument('--output', type=Path, required=True)
    diff = commands.add_parser('compare')
    diff.add_argument('reports', nargs=2, type=Path)
    args = parser.parse_args()
    if args.command == 'record':
        if args.output.exists():
            parser.error('History already exists')
        report = capture(args.series, args.runner, args.repeats)
        validate(report)
        content = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as out:
            out.write(content + '\n')
    else:
        pair = [json.loads(path.read_text(encoding='utf-8')) for path in args.reports]
        print(json.dumps(compare(*pair), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
