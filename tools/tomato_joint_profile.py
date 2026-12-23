#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Attribute work for the budgeted Tomato batch in an isolated process (#574)."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
import sys

from tools import performance_budgets as budgets

# Frame names are scoped to the package. The inner evaluate counts requests,
# including rejected and cached trials, before JointProblem.evaluate is called.
_SEARCH = '_search_joint_problem'
_EVENTS = {
    ('aqueous_model', '_solve'): 'solves',
    ('joint_sensitivity', '_charge_gradient'): 'charge_gradients',
    ('joint_active_set', '_face_direction'): 'refinements',
    ('joint_solver', _SEARCH + '.<locals>.evaluate'): 'joint_evaluations',
}
_SECTIONS = {
    ('joint_solver', _SEARCH): 'joint/search',
    ('joint_solver', _SEARCH + '.<locals>.trial'): 'joint/trial',
    ('joint_solver', _SEARCH + '.<locals>.finish'): 'joint/finish',
    ('joint_solver', '_polish_direction'): 'joint/polishing/single',
    ('joint_polishing', 'block_polish_direction'): 'joint/polishing/block',
    ('joint_active_set', '_face_direction'): 'joint/refinement/face',
    ('calculated_ph', 'calculate_equilibrium_ph'): 'outside/ph',
    ('joint_workflow', 'joint_candidate'): 'outside/candidate',
    ('batch_summary', '_chemistry_and_ec'): 'outside/summary',
}


def _function(frame):
    module = frame.f_globals.get('__name__', '')
    return (
        (module.removeprefix('flahax.'), frame.f_code.co_qualname)
        if module.startswith('flahax.')
        else None
    )


def _section(frame):
    while frame is not None:
        function = _function(frame)
        if function == ('joint_active_set', 'whole_mix_trial'):
            return 'joint/refinement/trial' if frame.f_locals['refine'] else 'joint/whole_mix'
        if function in _SECTIONS:
            return _SECTIONS[function]
        frame = frame.f_back
    raise ValueError('Unattributed Tomato work')


def _observe(rows, attempts):
    previous = Counter()

    def observe(frame, event, result):
        nonlocal previous
        if event not in ('call', 'return') or frame.f_code.co_name not in (
            '_solve',
            '_charge_gradient',
            '_face_direction',
            'evaluate',
            'whole_mix_trial',
        ):
            return
        function = _function(frame)
        if function == ('joint_active_set', 'whole_mix_trial'):
            if event == 'return' and frame.f_locals['refine']:
                # Refinement trials run sequentially. Include their nested face probes.
                current = sum(
                    (row for path, row in rows.items() if path.startswith('joint/refinement/')),
                    Counter(),
                )
                attempts.append(dict(returned_step=result is not None, work=current - previous))
                previous = current
            return
        metric = _EVENTS.get(function)
        if event == 'call' and metric:
            rows[_section(frame)][metric] += 1
        elif event == 'return' and metric == 'solves' and result is not None:
            # As in #572 a failed attempt counts as a solve, with no returned iterations.
            rows[_section(frame)]['newton_iterations'] += result.iterations

    return observe


def _check_totals(rows, totals):
    observed = Counter()
    for row in rows:
        observed.update(row)
    for metric in sorted(totals.keys() | observed.keys()):
        if observed[metric] != totals.get(metric):
            raise ValueError(
                f'{metric}: attributed {observed[metric]}, expected {totals.get(metric)}'
            )


def _reconcile(rows, totals):
    """Only leaf rows are additive. Parent subtotals are for inspection."""
    _check_totals(rows.values(), totals)
    parents = defaultdict(Counter)
    for path, row in rows.items():
        parts = path.split('/')
        for end in range(1, len(parts)):
            parents['/'.join(parts[:end])].update(row)
    return dict(parents)


def _batch(inputs):
    from flahax.batch_request import BatchOptions, run_batch
    from flahax.progress import reporting

    events = []
    with reporting(lambda *args: events.append(args)):
        summary = run_batch(BatchOptions(**deepcopy(inputs)))
    return summary, events


def _measure(inputs):
    rows = defaultdict(Counter)
    attempts = []
    with budgets.counted_search_work() as counts:
        previous = sys.getprofile()
        try:
            sys.setprofile(_observe(rows, attempts))
            summary, events = _batch(inputs)
        finally:
            sys.setprofile(previous)
    joint = budgets._converged_joint(summary)
    budgets._solver_counts(budgets.SEARCH, counts)
    counts.update(joint_evaluations=joint['evaluations'], joint_iterations=joint['iterations'])
    # joint_workflow exports iterationsUsed. Count the corresponding progress events.
    steps = [done for stage, done, _ in events if stage == 'pH and recipe search, iteration']
    if steps != list(range(1, len(steps) + 1)):
        raise ValueError('Unexpected joint iteration sequence')
    rows['joint/search']['joint_iterations'] = len(steps)
    parents = _reconcile(rows, counts)
    _check_totals((a['work'] for a in attempts), parents.get('joint/refinement', {}))
    return (
        summary,
        events,
        dict(
            total=counts,
            exclusive=dict(rows),
            inclusive=parents,
            refinement_attempts=attempts,
            stationarity_residual=joint['stationarityResidual'],
            reason=joint['reason'],
            status=summary['status'],
        ),
    )


def profile():
    """Reject any difference in the complete batch result or progress stream."""
    inputs = budgets._search_inputs()[budgets.SEARCH]
    ordinary, progress = _batch(inputs)
    budgets._converged_joint(ordinary)
    summary, events, report = _measure(inputs)
    if ordinary != summary or progress != events:
        raise ValueError('Profile changed the batch result or progress')
    revision = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=budgets.ROOT, text=True
    ).strip()
    changes = subprocess.check_output(['git', 'status', '--porcelain', '-uno'], cwd=budgets.ROOT)
    return dict(
        revision=revision,
        tracked_changes=bool(changes),
        python=platform.python_version(),
        implementation=platform.python_implementation(),
        platform=platform.platform(),
        inputs=inputs,
        matched_ordinary=True,
        progress_events=len(events),
        **report,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = profile()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8'
    )


if __name__ == '__main__':
    main()
