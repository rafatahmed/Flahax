#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Attribute Tomato batch work and cap trials in an isolated process."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
import sys

from tools import performance_budgets as budgets

# Scope frames to the package. The inner evaluate counts requests,
# including rejected and cached trials, before JointProblem.evaluate.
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


class _CapTrace:
    """Observe whole_mix_trial without replaying its decisions."""

    def __init__(self):
        self.details = []
        self.work = None
        self.trial = None

    def begin(self, iteration):
        self.work = Counter()
        self.details.append(dict(iteration=iteration, probes=self.work, trials=[]))

    def finish_trial(self, state):
        if self.trial is None:
            return
        trial = self.trial
        self.trial = None
        if 'outcome' in trial:
            return
        if abs(state['value'][0]['chargeResidual']) > state['charge_tolerance']:
            trial['outcome'] = 'charge_outside_tolerance'
        else:
            # Feasible but never reached the stationarity callback.
            trial['outcome'] = 'objective_rejected'

    def endpoint(self, state, start, result):
        # Backtracks start at the original point. Corrections start at
        # the current trial, even if it has numerically similar doses.
        if start is state['point']:
            self.finish_trial(state)
            self.work = Counter()
            self.trial = dict(
                alpha=state['alpha'],
                initial=self.work,
                corrections=Counter(),
                stationarity=Counter(),
                stops=[],
            )
            self.details[-1]['trials'].append(self.trial)
            if result == start:
                self.trial['outcome'] = 'no_movement'
        else:
            self.work = self.trial['corrections']
            if result == start:
                self.trial['stops'].append('no_charge_movement')
            elif abs(result[-1] - state['point'][-1]) > state['radius']:
                self.trial['stops'].append('radius')

    def evaluation(self, state, result, reason):
        if self.work is self.trial['initial']:
            if result is None:
                self.trial['outcome'] = reason
        elif result is None:
            self.trial['stops'].append(reason)
        elif abs(result[1][-1]) >= abs(state['value'][1][-1]):
            self.trial['stops'].append('no_charge_improvement')

    def observe(self, frame, event, result):
        function = _function(frame)
        if function == ('joint_active_set', 'whole_mix_trial'):
            state = frame.f_locals
            caller = frame.f_back.f_locals
            iteration = caller['iteration'] + 1
            if state['refine']:
                if event == 'call':
                    self.begin(iteration)
                    self.details[-1]['starting_residual'] = caller['stationary'][
                        'relativeResidual'
                    ]
                else:
                    self.finish_trial(state)
                    self.work = None
            elif event == 'return' and self.details and self.details[-1]['iteration'] == iteration:
                self.details[-1]['plain_fallback_returned_step'] = result is not None
        elif self.work is not None and _function(frame.f_back) == (
            'joint_active_set',
            'whole_mix_trial',
        ):
            state = frame.f_back.f_locals
            if event == 'return' and function == ('joint_active_set', 'feasible_endpoint'):
                self.endpoint(state, frame.f_locals['point'], result)
            elif event == 'return' and function == (
                'joint_solver',
                _SEARCH + '.<locals>.evaluate',
            ):
                self.evaluation(state, result, frame.f_locals['diagnostics']['lastError'])
            elif function == ('joint_solver', _SEARCH + '.<locals>.improves_stationarity'):
                if event == 'call':
                    self.work = self.trial['stationarity']
                else:
                    self.trial['relative_residual'] = frame.f_locals['trial_check'][
                        'relativeResidual'
                    ]
                    self.trial['outcome'] = 'accepted' if result else 'stationarity_rejected'

    def reconcile(self, attempts):
        for detail, attempt in zip(self.details, attempts, strict=True):
            rows = [detail['probes']]
            for trial in detail['trials']:
                rows.extend(trial[key] for key in ('initial', 'corrections', 'stationarity'))
            _check_totals(rows, attempt['work'])
            outcomes = [t['outcome'] for t in detail['trials']]
            accepted = outcomes[-1:] == ['accepted']
            if accepted != attempt['returned_step'] or 'accepted' in outcomes[:-1]:
                raise ValueError('Inconsistent refinement outcome')


def _observe(rows, attempts, caps=None):
    previous = Counter()

    def observe(frame, event, result):
        nonlocal previous
        if event not in ('call', 'return') or frame.f_code.co_name not in (
            '_solve',
            '_charge_gradient',
            '_face_direction',
            'evaluate',
            'whole_mix_trial',
            'feasible_endpoint',
            'improves_stationarity',
        ):
            return
        if caps is not None:
            caps.observe(frame, event, result)
        function = _function(frame)
        if function == ('joint_active_set', 'whole_mix_trial'):
            if event == 'return' and frame.f_locals['refine']:
                # Sequential attempts include nested face probes.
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
            if caps is not None and caps.work is not None:
                caps.work[metric] += 1
        elif event == 'return' and metric == 'solves' and result is not None:
            # Failed solves return no iterations (#572).
            rows[_section(frame)]['newton_iterations'] += result.iterations
            if caps is not None and caps.work is not None:
                caps.work['newton_iterations'] += result.iterations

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
    """Sum leaf rows and report parent subtotals for inspection."""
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
    caps = _CapTrace()
    with budgets.counted_search_work() as counts:
        previous = sys.getprofile()
        try:
            sys.setprofile(_observe(rows, attempts, caps))
            summary, events = _batch(inputs)
        finally:
            sys.setprofile(previous)
    joint = budgets._converged_joint(summary)
    budgets._solver_counts(budgets.SEARCH, counts)
    counts.update(joint_evaluations=joint['evaluations'], joint_iterations=joint['iterations'])
    # Match the progress events to joint_workflow's iterationsUsed.
    steps = [done for stage, done, _ in events if stage == 'pH and recipe search, iteration']
    if steps != list(range(1, len(steps) + 1)):
        raise ValueError('Unexpected joint iteration sequence')
    rows['joint/search']['joint_iterations'] = len(steps)
    parents = _reconcile(rows, counts)
    _check_totals((a['work'] for a in attempts), parents.get('joint/refinement', {}))
    caps.reconcile(attempts)
    _check_totals((d['probes'] for d in caps.details), rows.get('joint/refinement/face', {}))
    return (
        summary,
        events,
        dict(
            total=counts,
            exclusive=dict(rows),
            inclusive=parents,
            refinement_attempts=attempts,
            cap_trials=caps.details,
            stationarity_residual=joint['stationarityResidual'],
            reason=joint['reason'],
            status=summary['status'],
        ),
    )


def profile():
    """Reject changes to the complete batch or progress stream."""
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
