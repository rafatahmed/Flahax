#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Attribute the two shipped strength searches, one at a time, in an isolated process."""

import argparse
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch

from tools import performance_budgets as budgets

EXAMPLES = {
    'standard': budgets.RATIO_EXAMPLE,
    'reserve': 'examples/steiner-nutrient-reserve-search.json',
}
METRICS = ('solves', 'newton_iterations')


def _snapshot(counts):
    return Counter({key: counts[key] for key in METRICS})


def _trace(payload, counts):
    """Charge nested work to its innermost section, including failed allocation attempts."""
    from flahax import ratio_analysis_uncertainty, ratio_ph_refinement, ratio_recipe, ratio_search
    from flahax.planning_cli import execute

    plan = ratio_search.plan_ratio_recipe
    refine = ratio_ph_refinement.refine_ph
    rows = []
    section = 'allocation'
    work = {}

    def measured(name, function):
        def call(*args, **kwargs):
            nonlocal section
            parent, section = section, name
            before = _snapshot(counts)
            try:
                return function(*args, **kwargs)
            finally:
                section = parent
                delta = _snapshot(counts) - before
                work.setdefault(name, Counter()).update(delta)
                # The parent will record its inclusive delta when it returns.
                work.setdefault(parent, Counter()).subtract(delta)

        return call

    def candidate(*, counted_mmol_l, **options):
        nonlocal work
        work = {}
        row = dict(strength=counted_mmol_l, work=work, scenarios=0)
        rows.append(row)
        before = _snapshot(counts)
        try:
            recipe = plan(counted_mmol_l=counted_mmol_l, **options)
            row['scenarios'] = recipe.get('uncertainty_verification', {}).get('scenario_count', 0)
            return recipe
        finally:
            row['total'] = _snapshot(counts)
            row['total'].subtract(before)
            work.setdefault('allocation', Counter()).update(row['total'])

    def grid(solve_at, base_grid, phases, si_limit):
        base = set(base_grid)
        initial = measured(section + '_grid', solve_at)
        adaptive = measured(section + '_refinement', solve_at)
        return refine(
            lambda ph: initial(ph) if ph in base else adaptive(ph), base_grid, phases, si_limit
        )

    nominal = measured('nominal', ratio_recipe.verify_rounded_recipe)
    scenarios = measured('scenario', ratio_analysis_uncertainty.verify_analysis_uncertainty)
    with (
        patch.object(ratio_search, 'plan_ratio_recipe', candidate),
        patch.object(ratio_recipe, 'verify_rounded_recipe', nominal),
        patch.object(ratio_analysis_uncertainty, 'verify_analysis_uncertainty', scenarios),
        patch.object(ratio_ph_refinement, 'refine_ph', grid),
    ):
        result = execute('ratio', payload)
    return result, rows


def _report(result, rows, counts):
    budgets._verified_ratio(result)
    statuses = {item['strength_mmol_l']: item['status'] for item in result['evaluations']}
    # Both shipped grids have distinct strengths. The search finishes the grid
    # before narrowing any bracket, then always rebuilds the selected recipe.
    scan = result['initial_scan_points']
    if (
        len(rows) != result['evaluation_count'] + 1
        or len(statuses) != result['evaluation_count']
        or rows[-1]['strength'] != result['requested_strength_mmol_l']
        or {row['strength'] for row in rows[:-1]} != set(statuses)
    ):
        raise ValueError('Candidate trace does not match search evaluations and rebuild')
    stages = {}
    total = Counter()
    for index, row in enumerate(rows):
        stage = 'scan' if index < scan else 'transition'
        if index == len(rows) - 1:
            stage = 'rebuild'
        row['stage'] = stage
        row['status'] = statuses[row['strength']]
        if sum(row['work'].values(), Counter()) != row['total']:
            raise ValueError('Candidate work does not reconcile')
        group = stages.setdefault(stage, dict(candidates=0, scenarios=0, total=Counter(), work={}))
        group['candidates'] += 1
        group['scenarios'] += row['scenarios']
        group['total'].update(row['total'])
        for name, values in row['work'].items():
            group['work'].setdefault(name, Counter()).update(values)
        total.update(row['total'])
    if total != _snapshot(counts):
        raise ValueError('Unattributed work outside candidate planning')
    return dict(
        evaluations=result['evaluation_count'], total=total, stages=stages, candidates=rows
    )


def profile(example):
    path = EXAMPLES[example]
    payload = json.loads((budgets.ROOT / path).read_text(encoding='utf-8'))
    with budgets.counted_search_work() as counts:
        result, rows = _trace(payload, counts)
    return dict(example=path, **_report(result, rows, counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('example', choices=EXAMPLES)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = profile(args.example)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['stages'], indent=2))


if __name__ == '__main__':
    main()
