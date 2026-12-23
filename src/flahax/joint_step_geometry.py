# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Step limits and linearization for joint search and polishing."""

import math

from .float_sum import float_sum


def _fraction(point, direction, constraints):
    """Largest feasible fraction up to one; step inside rounded upper
    boundaries.
    """
    alpha = 1.0
    for row, bound in constraints:
        slope = float_sum(a * d for a, d in zip(row, direction))
        if slope > 0:
            slack = bound - float_sum(a * x for a, x in zip(row, point))
            alpha = min(alpha, max(0.0, slack / slope))
    return math.nextafter(alpha, 0.0) if 0 < alpha < 1 else alpha


def _implicit_matrix(problem, value, scales, charge_scale):
    from .joint_sensitivity import equilibrium_charge_gradient

    sources = (*problem.fertilizers, problem.reagent)
    matrix = [
        [
            1000 * source.fraction(row['symbol']) * scale / row['target']
            for source, scale in zip(sources, scales)
        ]
        for row in value[0]['rows']
        if row['target'] is not None and row['target'] > 0
    ]
    gradient = equilibrium_charge_gradient(problem, value[0])
    matrix.append([v * h / charge_scale for v, h in zip(gradient, scales)])
    return matrix


def _chemical_widths(problem, value, scales, radius):
    # These are local trust widths, not hard product restrictions. They
    # update with the current analytical inventory and permit growth
    # from zero doses.
    totals = value[0]['equilibrium'].totals
    widths = []
    for source, scale in zip((*problem.fertilizers, problem.reagent), scales):
        capacities = [
            totals[b]
            * problem.solvent_mass_kg
            / (coefficient * problem.final_volume_litres * scale)
            for b, coefficient in source.components.items()
            if coefficient > 0 and totals.get(b, 0) > 0
        ]
        widths.append(min([radius] + capacities))
    return widths
