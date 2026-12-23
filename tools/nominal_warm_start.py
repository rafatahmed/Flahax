#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Compare cold and nearest-state nominal grids on the shipped Steiner search.

Run in an isolated process. Only the experimental grid callback is seeded.
"""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import platform
from unittest.mock import patch

from tools import performance_budgets as budgets

TOLERANCE = 1e-9  # Absolute comparison reference in tests/test_ph_warm_start.py.


def _seeded(solve_at, work):
    from flahax import ratio_ph_refinement, ratio_verification

    solve = ratio_verification.solve
    reference = None

    def seeded(ph, start):
        def solve_point(totals, value):
            nonlocal reference
            if reference is None:
                reference = totals.copy()
            if totals != reference:
                raise ValueError('Cannot share a seed across different totals')
            return solve(totals, value, start=start)

        before = work['solves']
        # The nominal callback owns the totals. Leave root finding and allocation cold.
        with patch.object(ratio_verification, 'solve', solve_point):
            state = solve_at(ph)
        if work['solves'] == before:
            raise ValueError('Nominal callback bypassed the solver')
        if start is not None:
            work['seeded'] = work.get('seeded', 0) + 1
            if work['solves'] - before > 1:
                work['fallbacks'] = work.get('fallbacks', 0) + 1
        return state

    return ratio_ph_refinement.warm_started(seeded)


def _run(payload, warm):
    from flahax import ratio_ph_refinement, ratio_search, ratio_verification
    from flahax.planning_cli import execute

    refine = ratio_ph_refinement.refine_ph
    shrink = ratio_verification.shrink_bracket
    plan = ratio_search.plan_ratio_recipe
    grids = []
    candidates = []

    def rounded_root(*args, **kwargs):
        # Endpoint charges come from the grid, so the cold root search can change length.
        before = work['solves']
        bracket = shrink(*args, **kwargs)
        work['root_solves'] += work['solves'] - before
        return bracket

    def grid(solve_at, points, phases, limit):
        callback = _seeded(solve_at, work) if warm else solve_at
        before = work['solves']
        states, info = refine(callback, points, phases, limit)
        work['grid_solves'] += work['solves'] - before
        grids.append(
            {
                ph: (
                    s.charge_balance,
                    s.ionic_strength,
                    {p: s.saturation_indices[p] for p in phases},
                )
                for ph, s in states.items()
            }
        )
        return states, info

    def candidate(*, counted_mmol_l, **options):
        before = len(grids)
        recipe = plan(counted_mmol_l=counted_mmol_l, **options)
        if len(grids) != before + 1:
            raise ValueError('Expected one nominal grid per candidate')
        rounded = recipe['rounded_verification']
        candidates.append((counted_mmol_l, rounded))
        return recipe

    with (
        budgets.counted_search_work() as work,
        patch.object(ratio_ph_refinement, 'refine_ph', grid),
        patch.object(ratio_verification, 'shrink_bracket', rounded_root),
        patch.object(ratio_search, 'plan_ratio_recipe', candidate),
    ):
        work.update(seeded=0, fallbacks=0, grid_solves=0, root_solves=0)
        result = execute('ratio', deepcopy(payload))
    budgets._verified_ratio(result)
    strengths = [s for s, _ in candidates]
    if (
        len(set(strengths[:-1])) != result['evaluation_count']
        or sorted(strengths[:-1]) != [row['strength_mmol_l'] for row in result['evaluations']]
        or strengths[-1] != result['requested_strength_mmol_l']
        or candidates[-1][1] != result['recipe']['rounded_verification']
    ):
        raise ValueError('Candidate trace does not match evaluations and rebuild')
    budgets._solver_counts(budgets.RATIO_SEARCH, work)
    work['points'] = sum(map(len, grids))
    if warm and work['seeded'] != work['points'] - len(grids):
        raise ValueError('Expected one cold first point per nominal grid')
    # Pair by strength, keeping the final independent rebuild distinct from its scan.
    keys = [(s, i == len(candidates) - 1) for i, s in enumerate(strengths)]
    return result, work, dict(zip(keys, grids)), dict(zip(keys, (r for _, r in candidates)))


def _compare_points(cold, warm, limit):
    stats = {
        name: dict(comparisons=0, above_tolerance=0, max_abs=0.0)
        for name in ('si', 'charge_balance', 'ionic_strength')
    }
    nearest = {}
    flips = paired = 0

    def record(metric, a, b, where):
        delta = abs(a - b)
        if not math.isfinite(delta):
            raise ValueError(f'Nonfinite {metric} difference')
        row = stats[metric]
        row['comparisons'] += 1
        row['above_tolerance'] += int(delta > TOLERANCE)
        if delta > row['max_abs']:
            row.update(max_abs=delta, worst=dict(where, cold=a, warm=b))

    for key in sorted(cold.keys() & warm.keys()):
        for ph in sorted(cold[key].keys() & warm[key].keys()):
            paired += 1
            where = dict(strength_mmol_l=key[0], rebuild=key[1], ph=ph)
            a, b = cold[key][ph], warm[key][ph]
            record('charge_balance', a[0], b[0], where)
            record('ionic_strength', a[1], b[1], where)
            if a[2].keys() != b[2].keys():
                raise ValueError('Different selected phases')
            for phase, x in a[2].items():
                y = b[2][phase]
                record('si', x, y, dict(where, phase=phase))
                for threshold in (0.0, limit):
                    flips += int((x >= threshold) != (y >= threshold))
                    distance = min(abs(x - threshold), abs(y - threshold))
                    name = str(threshold)
                    if name not in nearest or distance < nearest[name]['distance']:
                        nearest[name] = dict(where, phase=phase, cold=x, warm=y, distance=distance)
    return dict(stats, paired_points=paired, threshold_flips=flips, nearest=nearest)


def _differences(a, b, path=''):
    """Collapse repeated list entries to field paths, including the rebuilt recipe."""
    if a == b:
        return set()
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        return set().union(*(_differences(a[k], b[k], f'{path}.{k}') for k in a))
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return set().union(*(_differences(x, y, path + '[]') for x, y in zip(a, b)))
    return {path.lstrip('.')}


def _crossings(rows):
    return {k: v['ph_refinement']['crossing_brackets'] for k, v in rows.items()}


def _decisions(rows):
    fields = ('status', 'failed_phases', 'rounded_ph_in_range', 'si_required_below')
    return {key: tuple(row[field] for field in fields) for key, row in rows.items()}


def compare():
    payload = budgets._search_inputs()[budgets.RATIO_SEARCH]
    cold, cwork, cgrid, crows = _run(payload, False)
    warm, wwork, wgrid, wrows = _run(payload, True)
    limit = cold['recipe']['rounded_verification']['si_required_below']
    points = _compare_points(cgrid, wgrid, limit)
    for counts, rows in ((cwork, crows), (wwork, wrows)):
        counts['crossings'] = sum(
            len(brackets) for phases in _crossings(rows).values() for brackets in phases.values()
        )
        counts['passed'] = sum(r['status'] == 'passed' for r in rows.values())
    same = dict(
        candidate_order=list(crows) == list(wrows),
        grids={k: set(v) for k, v in cgrid.items()} == {k: set(v) for k, v in wgrid.items()},
        crossings=_crossings(crows) == _crossings(wrows),
        coverage=cold['coverage'] == warm['coverage']
        and {k: v['ph_refinement'] for k, v in crows.items()}
        == {k: v['ph_refinement'] for k, v in wrows.items()},
        rounded=_decisions(crows) == _decisions(wrows),
        selection=cold['requested_strength_mmol_l'] == warm['requested_strength_mmol_l'],
        brackets=cold['transition_brackets'] == warm['transition_brackets'],
        rebuilt_recipe=cold['recipe'] == warm['recipe'],
    )
    return dict(
        example=budgets.RATIO_EXAMPLE,
        inputs=payload,
        python=platform.python_version(),
        tolerance=TOLERANCE,
        cold=cwork,
        warm=wwork,
        candidate_calls=[len(crows), len(wrows)],
        selected_mmol_l=[r['requested_strength_mmol_l'] for r in (cold, warm)],
        rebuilt_ph=[r['recipe']['rounded_verification']['rounded_ph'] for r in (cold, warm)],
        transition_brackets=[r['transition_brackets'] for r in (cold, warm)],
        same=same,
        points=points,
        changed_fields=sorted(_differences(cold, warm)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = compare()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
