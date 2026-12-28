#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Measure setup and pH work in the shipped reserve search,
in an isolated process.
"""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter_ns
from unittest.mock import patch

from tools import performance_budgets as budgets
from tools import ratio_search_profile as search


class _Candidate:
    """Time only the path from each scenario notification through
    its pH grid.
    """

    def __init__(self):
        self.start = None
        self.times = Counter()
        self.calls = Counter()
        self.water_ns = 0

    def begin(self):
        if self.start is not None:
            raise ValueError('Scenario did not reach its grid')
        self.calls['setup'] += 1
        self.water_ns = 0
        self.start = perf_counter_ns()

    def grid(self, refine, solve_at, base, phases, limit):
        if self.start is None:
            return refine(solve_at, base, phases, limit)  # Nominal verification.
        self.times['setup'] += perf_counter_ns() - self.start - self.water_ns
        self.start = None
        initial = set(base)
        elapsed = 0

        def timed(ph):
            nonlocal elapsed
            name = 'base' if ph in initial else 'adaptive'
            before = perf_counter_ns()
            state = solve_at(ph)
            delta = perf_counter_ns() - before
            elapsed += delta
            self.times[name] += delta
            self.calls[name] += 1
            return state

        before = perf_counter_ns()
        result = refine(timed, base, phases, limit)
        self.times['grid_control'] += perf_counter_ns() - before - elapsed
        return result

    def check(self, verification):
        completed = verification['scenario_count']
        if (
            self.start is not None
            or completed != verification.get('planned_scenarios', 0)
            or completed < verification.get('required_scenarios', 0)
            or any(self.calls[k] != completed for k in ('setup', 'water', 'reconstruct'))
        ):
            raise ValueError('Scenario setup does not match completed coverage')
        grids = verification['ph_refinement']['scenarios']
        if (
            len(grids) != completed
            or not all(g['complete'] for g in grids)
            or sum(g['base_points'] for g in grids) != self.calls['base']
            or sum(g['added_points'] for g in grids) != self.calls['adaptive']
        ):
            raise ValueError('Scenario grid counts do not match verification')


def _trace(payload, counts):
    from flahax import measured_water, ratio_analysis_uncertainty as analysis
    from flahax import ratio_ph_refinement, ratio_search

    plan = ratio_search.plan_ratio_recipe
    report = analysis.report
    solve = measured_water.solve
    reconstruct = analysis.reconstruct_products
    refine = ratio_ph_refinement.refine_ph
    candidates = []
    water_inputs = set()
    mixtures = set()

    def candidate(**kwargs):
        current = _Candidate()
        candidates.append(current)
        recipe = plan(**kwargs)
        current.check(recipe['uncertainty_verification'])
        return recipe

    def progress(*args):
        report(*args)
        candidates[-1].begin()

    def water(totals, ph, **kwargs):
        current = candidates[-1]
        if current.start is None:
            return solve(totals, ph, **kwargs)
        before = perf_counter_ns()
        result = solve(totals, ph, **kwargs)
        elapsed = perf_counter_ns() - before
        current.water_ns += elapsed
        current.times['water'] += elapsed
        current.calls['water'] += 1
        water_inputs.add((tuple(sorted(totals.items())), ph, tuple(kwargs['phases'])))
        return result

    def products(*args, **kwargs):
        result = reconstruct(*args, **kwargs)
        candidates[-1].calls['reconstruct'] += 1
        mixtures.add(tuple(sorted(result['aqueous_totals_mol_kg'].items())))
        return result

    def grid(*args):
        return candidates[-1].grid(refine, *args)

    # The existing profiler captures these wrappers and still
    # accounts for retries.
    with (
        patch.object(ratio_search, 'plan_ratio_recipe', candidate),
        patch.object(analysis, 'report', progress),
        patch.object(measured_water, 'solve', water),
        patch.object(analysis, 'reconstruct_products', products),
        patch.object(ratio_ph_refinement, 'refine_ph', grid),
    ):
        result, rows = search._trace(payload, counts)
    return result, rows, candidates, len(water_inputs), len(mixtures)


def _compare(payload, *, include_result=False):
    from flahax.planning_cli import execute

    before = perf_counter_ns()
    ordinary = execute('ratio', deepcopy(payload))
    ordinary_ns = perf_counter_ns() - before
    budgets._verified_ratio(ordinary)
    before = perf_counter_ns()
    with budgets.counted_search_work() as counts:
        result, rows, candidates, waters, mixtures = _trace(deepcopy(payload), counts)
    profiled_ns = perf_counter_ns() - before
    if result != ordinary:
        raise ValueError('Profile changed the reserve result')
    budgets._solver_counts(budgets.RATIO_SEARCH, counts)
    trace = search._report(result, rows, counts)
    stages = trace['stages']
    times = Counter()
    for row, current in zip(rows, candidates, strict=True):
        if current.start is not None or current.calls['setup'] != row['scenarios']:
            raise ValueError('Incomplete scenario trace')
        stage = stages[row['stage']]
        stage.setdefault('times_ns', Counter()).update(current.times)
        stage.setdefault('calls', Counter()).update(current.calls)
        times.update(current.times)
    scenarios = sum(s['scenarios'] for s in stages.values())
    if not scenarios or sum(times.values()) > profiled_ns:
        raise ValueError('Invalid reserve timing coverage')
    return dict(
        total=trace['total'],
        stages=stages,
        scenarios=scenarios,
        times_ns=times,
        distinct_water_inputs=waters,
        distinct_mixtures=mixtures,
        matched_ordinary=True,
        **({'result': result} if include_result else {}),
        ordinary_ns=ordinary_ns,
        profiled_ns=profiled_ns,
    )


def profile():
    path = search.EXAMPLES['reserve']
    payload = json.loads((budgets.ROOT / path).read_text(encoding='utf-8'))
    revision = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=budgets.ROOT, text=True
    ).strip()
    changes = subprocess.check_output(['git', 'status', '--porcelain', '-uno'], cwd=budgets.ROOT)
    return dict(
        example=path,
        revision=revision,
        tracked_changes=bool(changes),
        python=platform.python_version(),
        platform=platform.platform(),
        **_compare(payload),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = profile()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
