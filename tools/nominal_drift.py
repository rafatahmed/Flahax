#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Replay nominal Steiner saturation differences at fixed inputs."""

import argparse
import json
import math
from pathlib import Path
import platform
from unittest.mock import patch

from tools import nominal_warm_start as nominal

PHASE = 'Hydroxylapatite'


def _warm(payload):
    from flahax import ratio_verification

    solve = ratio_verification.solve
    grids = []

    def observe(totals, ph, **kwargs):
        state = solve(totals, ph, **kwargs)
        # Only #573's seeded grid passes start explicitly, even on
        # its first point. Exclude the unseeded rounded-root search.
        if 'start' in kwargs:
            seed = kwargs['start']
            if seed is None:
                grids.append({})
            grids[-1][ph] = (seed, state)
        return state

    with patch.object(ratio_verification, 'solve', observe):
        run = nominal._run(payload, True)
    return run, dict(zip(run[2], grids, strict=True))


def _evidence(state, reaction):
    terms = {
        name: power * (-state.ph if name == 'H+' else math.log10(state.activities[name]))
        for name, power in reaction['powers'].items()
    }
    si = state.saturation_indices[PHASE]
    return dict(
        si=si,
        terms=terms,
        recomputation_error=math.fsum([*terms.values(), -reaction['beta']]) - si,
        newton_iterations=state.iterations,
        residuals=state.residuals,
        diagnostics=state.numerical_diagnostics,
        ionic_strength=state.ionic_strength,
        water_activity=state.water_activity,
        charge=state.charge_balance,
        precipitated=state.precipitated,
    )


def _replay(states, ph, reference):
    from flahax import aqueous_model as model

    seed, warm = states[ph]
    earlier = list(states)[: list(states).index(ph)]
    nearest = min(earlier, key=lambda p: abs(p - ph))
    if states[nearest][1] is not seed or seed.totals != warm.totals:
        raise ValueError('Unexpected seed or changed totals')
    totals = warm.totals
    cold = model.solve(totals, ph)
    if (
        cold.charge_balance != reference[0]
        or cold.ionic_strength != reference[1]
        or any(cold.saturation_indices[p] != si for p, si in reference[2].items())
        or model.solve(totals, ph, start=seed) != warm
    ):
        raise ValueError('Replay differs from observed grid')
    reaction = model._phase_table()[PHASE]

    def pair(a, b):
        left, right = (_evidence(s, reaction) for s in (a, b))
        return dict(
            cold=left,
            warm=right,
            delta_si=right['si'] - left['si'],
            delta_terms={k: right['terms'][k] - v for k, v in left['terms'].items()},
        )

    # Restart both endpoints at their own pH. Do not alter any stop
    # threshold. A shared fixed ionic strength is a separate control.
    def restart(**kwargs):
        return pair(*(model.solve(totals, ph, start=s, **kwargs) for s in (cold, warm)))

    return dict(
        ph=ph,
        seed_ph=nearest,
        seed=_evidence(seed, reaction),
        totals=totals,
        reaction=reaction,
        observed=pair(cold, warm),
        continued=restart(),
        common_strength=restart(ionic_strength=cold.ionic_strength),
    )


def _compare(cold, warm):
    result, _, grids, rows = cold
    other, _, seeded, checks = warm
    if list(rows) != list(checks) or any(grids[k].keys() != seeded[k].keys() for k in rows):
        raise ValueError('Unpaired candidates or pH points')
    if any(
        row['aqueous_totals_mol_kg'] != checks[k]['aqueous_totals_mol_kg']
        for k, row in rows.items()
    ):
        raise ValueError('Different analytical totals')
    points = nominal._compare_points(
        grids, seeded, result['recipe']['rounded_verification']['si_required_below']
    )
    return dict(
        points=points,
        search_status=[result['status'], other['status']],
        decisions_match=nominal._decisions(rows) == nominal._decisions(checks),
        crossings_match=nominal._crossings(rows) == nominal._crossings(checks),
        transitions_match=result['transition_brackets'] == other['transition_brackets'],
        selected_strength=[r['requested_strength_mmol_l'] for r in (result, other)],
        doses_match=all(row['ingredients'] == checks[k]['ingredients'] for k, row in rows.items()),
        max_charge_residual_delta=max(
            abs(x - y)
            for k, row in rows.items()
            for x, y in zip(
                row['charge_residuals_mol_kg'], checks[k]['charge_residuals_mol_kg'], strict=True
            )
        ),
        max_phase_peak_delta=max(
            abs(peak['si'] - checks[k]['phase_maxima'][phase]['si'])
            for k, row in rows.items()
            for phase, peak in row['phase_maxima'].items()
        ),
        rebuild_doses_match=result['recipe']['ingredients'] == other['recipe']['ingredients'],
        rebuild_changed=sorted(nominal._differences(result['recipe'], other['recipe'])),
        rebuilt_ph=[r['recipe']['rounded_verification']['rounded_ph'] for r in (result, other)],
        propagated_fields=sorted(nominal._differences(result, other)),
    )


def diagnose():
    """Replay the largest Hydroxylapatite shift and a seeded control."""
    payload = nominal.budgets._search_inputs()[nominal.budgets.RATIO_SEARCH]
    cold = nominal._run(payload, False)
    warm, trace = _warm(payload)
    report = _compare(cold, warm)
    differences = {
        (k, ph): abs(value[2][PHASE] - warm[2][k][ph][2][PHASE])
        for k, grid in cold[2].items()
        for ph, value in grid.items()
        if trace[k][ph][0] is not None
    }
    key, worst = max(differences, key=differences.get)
    # Hold imposed pH fixed and choose a nearby strength below the
    # existing reference. Exclude the independent rebuild duplicate.
    control = min(
        (
            k
            for (k, ph), delta in differences.items()
            if ph == worst and not k[1] and k[0] != key[0] and delta <= nominal.TOLERANCE
        ),
        key=lambda k: abs(k[0] - key[0]),
    )
    return dict(
        report,
        python=platform.python_version(),
        inputs=payload,
        tolerance=nominal.TOLERANCE,
        cold_work=cold[1],
        warm_work=warm[1],
        cases={
            label: dict(
                strength_mmol_l=k[0],
                rebuild=k[1],
                **_replay(trace[k], worst, cold[2][k][worst]),
            )
            for label, k in [('worst', key), ('control', control)]
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = diagnose()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
