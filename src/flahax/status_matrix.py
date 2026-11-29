# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The status matrix: a verdict for each cell of a recipe and a separate
verdict for preparing it.

Every finding names its cell, a level, a stable code and a message. A
recipe cell is ready, requires_review or blocked; the recipe verdict is the
worst of the three recipe cells. Preparation (fits, not verified, does
not fit) is judged against the grower's equipment and never changes the
recipe verdict.
"""

from collections.abc import Mapping, Sequence

from .delivery_contracts import DeliveryError

CELLS = ('target_fit', 'chemical_stability', 'model_basis')
PREPARATION = 'preparation'
RECIPE_STATES = ('ready', 'requires_review', 'blocked')
PREPARATION_STATES = ('fits', 'not_verified', 'does_not_fit')

_LEVELS = {
    **{cell: ('requires_review', 'blocked') for cell in CELLS},
    PREPARATION: ('not_verified', 'does_not_fit'),
}


def finding(cell: str, level: str, code: str, message: str) -> dict:
    """One finding; refuses a cell it does not know or a level the cell
    cannot have.
    """
    if cell not in _LEVELS or level not in _LEVELS[cell]:
        raise DeliveryError('invalid_finding', f'{level!r} is not a level of cell {cell!r}')
    return {'cell': cell, 'level': level, 'code': code, 'message': message}


def _state(levels, order, default):
    """The worst of the given levels in ``order`` (worst last), or ``default``."""
    worst = default
    for level in levels:
        if order.index(level) > order.index(worst):
            worst = level
    return worst


def assemble(findings: Sequence[Mapping]) -> dict:
    """The matrix of a recipe from its findings: a state per cell, the
    preparation state and the recipe verdict (the worst recipe cell).
    """
    checked = [finding(f['cell'], f['level'], f['code'], f['message']) for f in findings]
    cells = {}
    for cell in CELLS:
        own = [f for f in checked if f['cell'] == cell]
        own.sort(key=lambda f: -RECIPE_STATES.index(f['level']))
        cells[cell] = {
            'state': _state((f['level'] for f in own), RECIPE_STATES, 'ready'),
            'findings': own,
        }
    prep = [f for f in checked if f['cell'] == PREPARATION]
    prep.sort(key=lambda f: -PREPARATION_STATES.index(f['level']))
    matrix = {
        'cells': cells,
        'preparation': {
            'state': _state((f['level'] for f in prep), PREPARATION_STATES, 'fits'),
            'findings': prep,
        },
    }
    matrix['recipe'] = recipe_verdict(matrix)
    return matrix


def recipe_verdict(matrix: Mapping) -> str:
    """The recipe verdict: the worst state of the three recipe cells."""
    return _state((c['state'] for c in matrix['cells'].values()), RECIPE_STATES, 'ready')


def extend(matrix: Mapping, findings: Sequence[Mapping]) -> dict:
    """The matrix with further findings added (for example the reagent
    preparation, known only after the volumes); the input is not changed.
    """
    existing = [f for c in matrix['cells'].values() for f in c['findings']]
    existing += matrix['preparation']['findings']
    return assemble([*existing, *findings])
