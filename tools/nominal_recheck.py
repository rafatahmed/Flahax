#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Test selective cold rechecks on the standard search (#596).

Run in a separate process. Never install these hooks in an application.
"""

import json
import platform
from unittest.mock import patch

from flahax import ratio_ph_refinement, ratio_search, ratio_verification
from tools import nominal_drift as drift
from tools import nominal_warm_start as nominal


def _grid(refine, solve_at, points, phases, limit):
    """Keep endpoints and adaptive points cold. Seed from the prior
    base point only within one rounded mixture.
    """
    solve = ratio_verification.solve
    interior = set(points[1:-1])
    previous = reference = None
    eligible = False

    def point(totals, ph):
        nonlocal previous, reference, eligible
        if reference is None:
            reference = totals.copy()
        if totals != reference:
            raise ValueError('Different nominal totals')
        if previous is None:
            state = solve(totals, ph)
            # Five calcium and three phosphate terms in #593. This is
            # a screening hypothesis, not a bound on later SI errors.
            eligible = (
                state.numerical_diagnostics['mass_action_log_residual'] <= nominal.TOLERANCE / 8
            )
        elif not eligible or ph not in interior:
            state = solve(totals, ph)
        else:
            state = solve(totals, ph, start=previous)
            if any(
                abs(state.saturation_indices.get(phase, float('inf')) - threshold)
                <= ratio_verification.SI_GUARD
                for phase in phases
                for threshold in (0.0, limit)
            ):
                state = solve(totals, ph)
        previous = state
        return state

    with patch.object(ratio_verification, 'solve', point):
        return refine(solve_at, points, phases, limit)


def experiment():
    """Install the candidate for search evaluations only."""
    search = ratio_search.search_ratio_recipe

    def run(**kwargs):
        if kwargs.get('products') is not None:
            return search(**kwargs)
        plan = ratio_search.plan_ratio_recipe
        refine = ratio_ph_refinement.refine_ph
        seen = set()

        def grid(solve_at, points, phases, limit):
            return _grid(refine, solve_at, points, phases, limit)

        def candidate(*, counted_mmol_l, **options):
            if counted_mmol_l in seen:  # Independent rebuild.
                return plan(counted_mmol_l=counted_mmol_l, **options)
            seen.add(counted_mmol_l)
            with patch.object(ratio_ph_refinement, 'refine_ph', grid):
                return plan(counted_mmol_l=counted_mmol_l, **options)

        with patch.object(ratio_search, 'plan_ratio_recipe', candidate):
            return search(**kwargs)

    return patch.object(ratio_search, 'search_ratio_recipe', run)


def compare(payload):
    from flahax import aqueous_model

    cold = nominal._run(payload, False)
    attempt = aqueous_model._solve
    seeded = failures = 0

    def observe(*args, **kwargs):
        nonlocal seeded, failures
        if kwargs.get('start') is None:
            return attempt(*args, **kwargs)
        seeded += 1
        try:
            return attempt(*args, **kwargs)
        except aqueous_model.DeliveryError:
            failures += 1
            raise

    with experiment(), patch.object(aqueous_model, '_solve', observe):
        trial = nominal._run(payload, False)
    trial[1].update(seeded=seeded, fallbacks=failures)
    report = drift._compare(cold, trial)
    return dict(
        report,
        inputs=payload,
        python=platform.python_version(),
        tolerance=nominal.TOLERANCE,
        cold_work=cold[1],
        trial_work=trial[1],
        same_evaluations=cold[0]['evaluations'] == trial[0]['evaluations'],
        same_coverage=cold[0]['coverage'] == trial[0]['coverage'],
        same_rebuild=cold[0]['recipe'] == trial[0]['recipe'],
    )


if __name__ == '__main__':
    standard = nominal.budgets._search_inputs()[nominal.budgets.RATIO_SEARCH]
    wide = dict(
        standard,
        strength_range=[1.4, 1.736328125],
        scan_points=3,
        strength_tolerance=0.2,
        ph_range=[6.1, 6.36],
    )
    print(
        json.dumps(dict(standard=compare(standard), wide=compare(wide)), indent=2, allow_nan=False)
    )
