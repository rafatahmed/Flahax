#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Split reserve grid callbacks into exclusive costs in one process."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from tools import reserve_setup_profile as setup


class _Callbacks:
    """Observe only the active scenario callback, including retries."""

    def __init__(self, model):
        self.phases = model._phase_table
        self.current = None
        self.rows = []

    def nearest(self, *args, **kwargs):
        if self.current is None:
            return min(*args, **kwargs)
        before = perf_counter_ns()
        result = min(*args, **kwargs)
        self.current['lookup_ns'] += perf_counter_ns() - before
        self.current['lookups'] += 1
        return result

    def attempt(self, *args, **kwargs):
        row = self.current
        if row is None:
            return self.solve(*args, **kwargs)
        self.prefix = 'retry_' if self.attempts else ''
        self.attempts += 1
        row['solves'] += 1
        row['seeded'] += int(kwargs.get('start') is not None)
        iterations = row['attempted_iterations']
        before = perf_counter_ns()
        try:
            state = self.solve(*args, **kwargs)
            if row['attempted_iterations'] - iterations != state.iterations:
                raise ValueError('Newton loop changed')
            row['newton_iterations'] += state.iterations
            if self.attempts > 1:
                row['retry_iterations'] += state.iterations
            return state
        finally:
            row[self.prefix + 'solver_ns'] += perf_counter_ns() - before

    def ranges(self, *args):
        # Only the Newton loop has this bound in aqueous_model.
        values = range(*args)
        if self.current is None or args != (150,):
            return values
        return self._iterations(values)

    def _iterations(self, values):
        row = self.current
        key = self.prefix + 'newton_ns'
        before = perf_counter_ns()
        try:
            for value in values:
                row['attempted_iterations'] += 1
                yield value
        finally:
            row[key] += perf_counter_ns() - before

    def phase_table(self):
        table = self.phases()
        if self.current is None:
            return table
        return _Phases(table, self)

    def callback(self, solve_at, base):
        initial = set(base)
        rows = self.rows[-1]

        def timed(ph):
            row = rows['base' if ph in initial else 'adaptive']
            row['callbacks'] += 1
            self.attempts = 0
            self.current = row
            try:
                return solve_at(ph)
            finally:
                self.current = None

        return timed


class _Phases:
    """Time the saturation comprehension while it consumes items."""

    def __init__(self, table, observer):
        self.table = table
        self.observer = observer

    def __getitem__(self, name):
        return self.table[name]

    def __contains__(self, name):
        return name in self.table

    def items(self):
        row = self.observer.current
        row['phase_passes'] += 1
        before = perf_counter_ns()
        yield from self.table.items()
        row[self.observer.prefix + 'phase_ns'] += perf_counter_ns() - before


def _split(row, work, calls, elapsed):
    if (
        row['callbacks'] != calls
        or row['lookups'] != calls
        or any(row[key] != work.get(key, 0) for key in setup.search.METRICS)
        or row['attempted_iterations'] < row['newton_iterations']
        or row['phase_passes'] < calls
        or row['solves'] < calls
    ):
        raise ValueError('Incomplete callback attribution')
    row['retries'] = row['solves'] - calls
    times = dict(lookup=row['lookup_ns'])
    for prefix in ('', 'retry_'):
        total = row[prefix + 'solver_ns']
        newton = row[prefix + 'newton_ns']
        phase = row[prefix + 'phase_ns']
        times[prefix + 'newton'] = newton
        times[prefix + 'phase'] = phase
        times[prefix + 'other_solver'] = total - newton - phase
    times['dispatch'] = elapsed - sum(times.values())
    if min(times.values()) < 0:
        raise ValueError('Overlapping callback timings')
    return dict(counts={k: v for k, v in row.items() if not k.endswith('_ns')}, exclusive_ns=times)


def profile():
    """Reuse the reserve comparison and its independent stage counts."""
    from flahax import aqueous_model as model, ratio_ph_refinement as refinement

    trace = setup._trace
    observer = _Callbacks(model)

    class Candidate(setup._Candidate):
        def __init__(self):
            super().__init__()
            observer.rows.append(dict(base=Counter(), adaptive=Counter()))

        def grid(self, refine, solve_at, base, phases, limit):
            if self.start is None:
                return super().grid(refine, solve_at, base, phases, limit)
            return super().grid(refine, observer.callback(solve_at, base), base, phases, limit)

    def instrument(payload, counts):
        # Capture the counted solver only after #575 installed it.
        observer.solve = model._solve
        with (
            patch.object(setup, '_Candidate', Candidate),
            patch.object(model, '_solve', observer.attempt),
            patch.object(model, '_phase_table', observer.phase_table),
            patch.object(model, 'range', observer.ranges, create=True),
            patch.object(refinement, 'min', observer.nearest, create=True),
        ):
            return trace(payload, counts)

    with patch.object(setup, '_trace', instrument):
        report = setup.profile()
    return _aggregate(report, observer.rows)


def _aggregate(report, candidates):
    if len(candidates) != sum(s['candidates'] for s in report['stages'].values()):
        raise ValueError('Unassigned candidate')
    rows = iter(candidates)
    exclusive = Counter()
    for stage in report['stages'].values():
        group = [next(rows) for _ in range(stage['candidates'])]
        stage['callbacks'] = {}
        exclusive['grid_control'] += stage['times_ns']['grid_control']
        for name, section in [('base', 'scenario_grid'), ('adaptive', 'scenario_refinement')]:
            counts = Counter()
            for item in group:
                counts.update(item[name])
            stage['callbacks'][name] = _split(
                counts,
                stage['work'].get(section, {}),
                stage['calls'][name],
                stage['times_ns'][name],
            )
            exclusive.update(stage['callbacks'][name]['exclusive_ns'])
        seeded = sum(r['counts'].get('seeded', 0) for r in stage['callbacks'].values())
        if seeded != stage['calls']['base'] + stage['calls']['adaptive'] - stage['scenarios']:
            raise ValueError('Expected one unseeded point per scenario')
    report['scenario_grid_exclusive_ns'] = exclusive
    report['overhead_ns'] = report['profiled_ns'] - report['ordinary_ns']
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = profile()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
