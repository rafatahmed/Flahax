# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Validate saved mix answers and metadata without reading files or prompting."""

from .delivery_contracts import DeliveryError
from .inputs import finite


def session_inputs(data):
    """User answers only; stored metadata cannot grant result
    acceptance.
    """
    return {k: v for k, v in data.items() if k != 'saved_state'}


def check_saved_state(data):
    """Validate versioned answers; legacy inputs have no asserted
    provenance.
    """
    from .canonical_result import digest

    if 'acceptance' in data or 'accepted' in data:
        raise DeliveryError('invalid_session', 'acceptance belongs to an exact saved result')
    if 'saved_state' not in data:
        return
    state = data['saved_state']
    if (
        not isinstance(state, dict)
        or set(state) != {'schema_version', 'inputs_sha256', 'references', 'sources'}
        or type(state['schema_version']) is not int
        or state['schema_version'] != 1
        or not isinstance(state['references'], dict)
        or not isinstance(state['sources'], dict)
        or state['inputs_sha256'] != digest(session_inputs(data))
    ):
        raise DeliveryError('invalid_session', 'saved session metadata or inputs changed')


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and (isinstance(value, int) or finite(value))
    )


def check_session(data, path):
    """The session read from ``path`` if it has the fields ``flahax
    mix`` writes, each of the right type; raises DeliveryError
    ``invalid_session`` naming the file and the field.
    """

    def bad(problem):
        raise DeliveryError('invalid_session', f'session file {path}: {problem}')

    if not isinstance(data, dict):
        bad('not a JSON object')
    if 'sonneveld_batch' in data:
        from .mix_sonneveld import check_batch_session

        check_batch_session(data)
        check_saved_state(data)
        return data
    for key in ('spec', 'water', 'water_share', 'limits', 'formula', 'store', 'acids', 'ph'):
        if key not in data:
            bad(f'{key!r} is missing')
    spec = data['spec']
    if not isinstance(spec, dict):
        bad("'spec' must be an object")
    for key in ('tank_litres', 'ratio', 'temperature_c', 'mode'):
        if key not in spec:
            bad(f"'spec.{key}' is missing")
    tanks = spec['tank_litres']
    if not isinstance(tanks, dict) or not all(_is_number(v) for v in tanks.values()):
        bad("'spec.tank_litres' must be an object of tank: litres")
    for key in ('ratio', 'temperature_c'):
        if not _is_number(spec[key]):
            bad(f"'spec.{key}' must be a number")
    if spec.get('irrigation_litres') is not None and not _is_number(spec['irrigation_litres']):
        bad("'spec.irrigation_litres' must be a number or null")
    for key in ('water', 'formula', 'store', 'mode'):
        value = spec[key] if key == 'mode' else data[key]
        if not isinstance(value, str):
            bad(f"'{'spec.' if key == 'mode' else ''}{key}' must be text")
    for key in ('water_share', 'ph'):
        if not _is_number(data[key]):
            bad(f'{key!r} must be a number')
    limits = data['limits']
    if not isinstance(limits, dict) or not all(_is_number(v) for v in limits.values()):
        bad("'limits' must be an object of ion: mg/L")
    acids = data['acids']
    if 'reagent_store' in data and (
        not isinstance(data['reagent_store'], str) or not data['reagent_store'].strip()
    ):
        bad("'reagent_store' must name an available reagent list or catalogue")
    if not isinstance(acids, list) or not all(isinstance(a, str) for a in acids):
        bad("'acids' must be a list of names")
    if 'depth' in data and (type(data['depth']) is not int or data['depth'] not in (1, 2, 3)):
        bad("'depth' must be 1, 2 or 3")
    if not isinstance(data.get('formula_title', ''), str):
        bad("'formula_title' must be text")
    confirmed = data.get('confirmed_products', [])
    if not isinstance(confirmed, list) or not all(isinstance(i, str) and i for i in confirmed):
        bad("'confirmed_products' must be a list of catalogue IDs")
    cap = data.get('max_solid_reagent_grams')
    if cap is not None and (not _is_number(cap) or cap < 0):
        bad("'max_solid_reagent_grams' must be nonnegative")
    check_saved_state(data)
    return data
