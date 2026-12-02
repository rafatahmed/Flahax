# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Implicit charge derivatives of the selected, phase-free aqueous
equations.

Mass-action, component balances, ionic strength and water activity are
differentiated simultaneously. No chemical coefficient or acceptance
threshold is introduced.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import reduce
import math
from math import gcd
from fractions import Fraction as F

from .aqueous_model import chemistry, LN10
from .delivery_contracts import DeliveryError
from .float_sum import float_sum


def _solve_integer(matrix, rhs):
    """Solve ``matrix @ x = rhs`` exactly for integer entries.

    Returns ``(solutions, determinant)``: ``solutions[c][i] / determinant`` is the exact
    ``x[i]`` for right-hand side ``c``. Fraction-free (Bareiss) elimination keeps every
    intermediate an integer, so small balance contributions are never rounded, and the
    solution is the same rational number any exact method gives.
    """
    n = len(matrix)
    count = len(rhs[0])
    width = n + count
    original = []
    for row, values in zip(matrix, rhs):
        full = [*row, *values]
        common = reduce(gcd, full)
        original.append([x // common for x in full] if common > 1 else full)
    rows = [row.copy() for row in original]
    previous = 1
    for k in range(n):
        pivot = next((i for i in range(k, n) if rows[i][k]), None)
        if pivot is None:
            raise DeliveryError('unresolved_sensitivity', 'singular equilibrium sensitivity')
        if pivot != k:
            rows[k], rows[pivot] = rows[pivot], rows[k]
        top = rows[k]
        lead = top[k]
        for i in range(k + 1, n):
            row = rows[i]
            factor = row[k]
            for j in range(k + 1, width):
                row[j] = (lead * row[j] - factor * top[j]) // previous
            row[k] = 0
        previous = lead
    determinant = previous
    solutions = []
    for c in range(count):
        scaled = [0] * n
        for i in range(n - 1, -1, -1):
            row = rows[i]
            numerator = determinant * row[n + c] - float_sum(
                row[j] * scaled[j] for j in range(i + 1, n)
            )
            scaled[i] = numerator // row[i]
        if any(
            float_sum(a * scaled[j] for j, a in enumerate(row[:n])) != determinant * row[n + c]
            for row in original
        ):
            raise DeliveryError('unresolved_sensitivity', 'sensitivity linear residual')
        solutions.append(scaled)
    return solutions, determinant


def _exact_linear(matrix, rhs):
    """Solve several right-hand sides, with Fraction entries, without losing small
    balance contributions.
    """
    n = len(matrix)
    count = len(rhs[0])
    rows = []
    for row, values in zip(matrix, rhs):
        full = [*row, *values]
        if not all(isinstance(x, (int, F)) for x in full):
            raise DeliveryError('unresolved_sensitivity', 'sensitivity linear residual')
        common = math.lcm(*[x.denominator for x in full])
        rows.append([x.numerator * (common // x.denominator) for x in full])
    solutions, determinant = _solve_integer([row[:n] for row in rows], [row[n:] for row in rows])
    return [[F(solutions[c][i], determinant) for c in range(count)] for i in range(n)]


# The gradient of each equilibrium met during one search. A cold recheck of a candidate builds a
# new state with the same content, so the search asks again for what it already differentiated
# (#414). Only inside ``shared_gradients()``; each search installs its own store.
_shared: ContextVar = ContextVar('charge_gradients', default=None)
_SHARED_LIMIT = 8192


@contextmanager
def shared_gradients():
    """Keep each equilibrium's charge gradient until the block ends, so a search
    differentiates every distinct equilibrium once.
    """
    token = _shared.set({})
    try:
        yield
    finally:
        _shared.reset(token)


def _equilibrium_key(eq):
    """Everything the gradient reads from one equilibrium, as a hashable key."""
    return (
        eq.ionic_strength,
        eq.water_activity,
        tuple(eq.species.items()),
        tuple(eq.totals.items()),
        tuple(eq.activities.items()),
        tuple(eq.precipitated.items()),
    )


def equilibrium_charge_gradient(problem, state):
    """Return d(charge mol/kg solvent)/d(product g/L), in problem source
    order. Inside ``shared_gradients()`` an equilibrium already differentiated for the same
    problem is answered from memory.
    """
    store = _shared.get()
    eq = state.get('equilibrium')
    if store is None or eq is None:
        return _charge_gradient(problem, state)
    key = _equilibrium_key(eq)
    known = store.get(key)
    if known is not None and known[0] is problem:
        return list(known[1])
    gradient = _charge_gradient(problem, state)
    if len(store) < _SHARED_LIMIT:
        store[key] = (problem, gradient)
    return list(gradient)


def _charge_gradient(problem, state):
    """Return d(charge mol/kg solvent)/d(product g/L), in problem source
    order.

    This differentiates aqueous_model's fixed-pH, variable-I mass-action
    equations. Positive components use log activities; absent components
    use their one-sided free-activity limit. The active water-activity
    floor has zero water derivative. Selected phases and an ambiguous
    floor boundary are unsupported, not feasible or infeasible
    conclusions. The supplied equilibrium must be freshly qualified
    separately; this derivative is not a physical-applicability
    certificate.
    """
    sources = (*problem.fertilizers, problem.reagent)
    eq = state.get('equilibrium')
    if (
        eq is None
        or problem.phases
        or any(eq.precipitated.values())
        or any(s.components is None for s in sources)
    ):
        raise DeliveryError('unresolved_sensitivity', 'phase-free complete chemistry required')
    bases = list(dict.fromkeys([*eq.totals, *[b for s in sources for b in s.components]]))
    n = len(bases)
    dimension = n + 2
    strength, water = eq.ionic_strength, eq.water_activity
    if strength <= 0 or water <= 0:
        raise DeliveryError('unresolved_sensitivity', 'invalid equilibrium activity state')
    root = math.sqrt(strength)
    permitted = set(bases) | {'H+', 'H2O'}
    records = [
        r for r in chemistry()['aqueous'] if r['name'] != 'H2O' and set(r['powers']) <= permitted
    ]
    amount_sum = float_sum(F(eq.species.get(r['name'], 0)) for r in records)
    floor = water == 0.9
    sheet = F(55.5084)
    if floor and amount_sum <= sheet * (1 - F(0.9)):
        raise DeliveryError('unresolved_sensitivity', 'water-activity floor boundary')
    # Each species touches few components and most partials are exactly zero, so only the
    # non-zero partials are built. Every variable's column is then accumulated as integers over
    # its own common denominator. Exact rational arithmetic gives the same value in any order,
    # so this is the same matrix the Fraction accumulation produced, in cheaper units.
    live = [[] for _ in range(dimension)]
    for index, record in enumerate(records):
        powers, z = record['powers'], record['charge']
        amount = F(eq.species.get(record['name'], 0))
        if amount in (F(1e-300), F(1e100)):
            raise DeliveryError('unresolved_sensitivity', 'mass-action clipping boundary')
        absent = [b for b in bases if b not in eq.totals and powers.get(b, 0)]
        for column, basis in enumerate(bases):
            power = powers.get(basis, 0)
            value = 0
            if basis in eq.totals:
                if power:
                    value = amount * F(power) * F(LN10)
            elif absent == [basis] and power == 1:
                log_gamma = (
                    -0.509 * z * z * (root / (1 + root) - 0.3 * strength) if z else 0.1 * strength
                )
                exponent = (
                    record['beta']
                    - problem.target_ph * powers.get('H+', 0)
                    + math.log10(water) * powers.get('H2O', 0)
                    - log_gamma
                    + math.fsum(
                        v * math.log10(eq.activities[b])
                        for b, v in powers.items()
                        if b in eq.totals
                    )
                )
                try:
                    value = F(10**exponent)
                except (OverflowError, ValueError) as error:
                    raise DeliveryError(
                        'unresolved_sensitivity', 'nonfinite boundary derivative'
                    ) from error
            elif basis in absent and (power < 0 or 0 < power < 1):
                raise DeliveryError('unresolved_sensitivity', 'singular boundary power')
            if value:
                live[column].append((index, value))
        # These are derivatives of the coefficients already used by
        # aqueous_model.
        gamma_prime = -0.509 * z * z * (1 / (2 * root * (1 + root) ** 2) - 0.3) if z else 0.1
        for column, value in (
            (n, -amount * F(LN10) * F(gamma_prime)),
            (n + 1, amount * F(powers.get('H2O', 0)) / F(water)),
        ):
            if value:
                live[column].append((index, value))
    row_of = {b: i for i, b in enumerate(bases)}
    # How one unit of a species' partial enters each total, as (slot, numerator, denominator):
    # slots 0..n-1 are the component balances, then the ionic-strength row, the charge gradient
    # and the plain sum that the water row uses.
    weights = {}

    def weights_of(index):
        if index not in weights:
            record = records[index]
            z = F(record['charge'])
            entries = []
            for b, power in record['powers'].items():
                if power and b in row_of:
                    w = F(power)
                    entries.append((row_of[b], w.numerator, w.denominator))
            if z:
                entries.append((n, z.numerator**2, 2 * z.denominator**2))
                entries.append((n + 1, z.numerator, z.denominator))
            entries.append((n + 2, 1, 1))
            weights[index] = entries
        return weights[index]

    # Matrix entry (i, j) times scale[j]; the last equation is also multiplied by the numerator
    # of the water-sum constant so every entry stays an integer. That equation's right-hand
    # side is zero in every column the gradient reads, so its multiplier never reaches it.
    transposed = []
    charge = []
    for column in range(dimension):
        terms = [
            (slot, w_num * v.numerator, w_den * v.denominator)
            for index, v in live[column]
            for slot, w_num, w_den in weights_of(index)
        ]
        scale = math.lcm(1, *[d for _, _, d in terms])
        totals = [0] * (n + 3)
        for slot, numerator, denominator in terms:
            totals[slot] += numerator * (scale // denominator)
        row = totals[:n]
        row.append((scale if column == n else 0) - totals[n])
        row.append(
            (scale * sheet.numerator if column == n + 1 else 0)
            + (0 if floor else totals[n + 2] * sheet.denominator)
        )
        transposed.append(row)
        charge.append(totals[n + 1])
    rhs = [
        [
            F(s.components.get(b, 0)) * F(problem.final_volume_litres) / F(problem.solvent_mass_kg)
            for s in sources
        ]
        for b in bases
    ]
    # q^T J^-1 B = z^T B, where J^T z = q. One exact adjoint solve
    # avoids carrying a separate large rational solution for every
    # product.
    solutions, determinant = _solve_integer(transposed, [[q] for q in charge])
    adjoint = solutions[0][:n]
    gradient = []
    try:
        for c in range(len(sources)):
            column = [row[c] for row in rhs]
            common = math.lcm(1, *[x.denominator for x in column])
            total = float_sum(
                y * (x.numerator * (common // x.denominator)) for y, x in zip(adjoint, column)
            )
            gradient.append(total / (determinant * common))
    except OverflowError as error:
        raise DeliveryError('unresolved_sensitivity', 'nonfinite charge sensitivity') from error
    if not all(map(math.isfinite, gradient)):
        raise DeliveryError('unresolved_sensitivity', 'nonfinite charge sensitivity')
    return gradient
