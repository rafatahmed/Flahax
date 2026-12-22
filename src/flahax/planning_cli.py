# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Interactive planning prompts and the existing JSON adapter entry points."""

import sys

from .delivery_contracts import DeliveryError
from .inputs import loads, read_json
from .planning_request import (
    execute as execute,
    recommend_request as recommend_request,
    serializable as serializable,
)


def _ask(label, *, optional=False):
    print(
        label + (' [blank = unavailable/skip]' if optional else '') + ': ',
        end='',
        file=sys.stderr,
        flush=True,
    )
    text = input().strip()
    if not text and not optional:
        raise DeliveryError('missing_field', label + ' is required; zero must be explicit')
    return text


def _json(label, *, optional=False):
    text = _ask(label + ' (JSON)', optional=optional)
    return loads(text, label) if text else None


def interactive(command):
    """Prompts go to stderr so stdout remains one machine-readable JSON
    result.
    """
    if command == 'workflow':
        path = _ask('Path to fertilizer JSON array (your actual product records)')
        payload = dict(
            salts=read_json(path, 'fertilizer'),
            targets=_json('Crop targets in elemental mg/L; N_NO3 and N_NH4 as N'),
            water=_json('YOUR water nutrients in mg/L; {} explicitly means all zero'),
            target_ph=float(_ask('Target pH')),
            final_volume_litres=float(_ask('Final irrigation solution volume L')),
        )
        payload['maximum_concentrations'] = _json(
            'Optional hard nutrient maxima mg/L', optional=True
        )
        payload['equilibrium'] = _json(
            'Complete water chemistry: water_totals mol/kg-water, water_mass_kg, '
            'water_analysis_id, '
            'temperature_c, phases (see '
            'docs/site-planning.md)',
            optional=True,
        )
        payload['acids'] = _json(
            'Acid selection: HNO3/H3PO4 products with assay/density/provenance and '
            'dose/nutrient limits '
            '(see docs/site-planning.md)',
            optional=True,
        )
        payload['stocks'] = _json(
            'Stock capacities, ratio, temperature and compatibility/solubility records '
            '(see docs/site-planning.md)',
            optional=True,
        )
        return payload
    if command == 'ec':
        payload = dict(
            doses_g_per_litre=_json('Exact SQM commercial product names mapped to FINAL g/L')
        )
        kind = _ask('Water input: ec or tds').lower()
        if kind == 'ec':
            payload['water_ec_ms_cm'] = float(_ask('Your source-water EC at 25 C, mS/cm'))
        elif kind == 'tds':
            payload['water_tds_ppm'] = float(_ask('Source-water meter TDS ppm'))
            payload['tds_factor'] = float(_ask('Meter TDS factor; no default'))
        else:
            raise DeliveryError('invalid_value', 'choose ec or tds')
        payload['temperature_c'] = float(_ask('Solution temperature C'))
        payload['channel'] = _ask('Location: irrigation or tank:<id>')
        payload['acid_added'] = _json('Has acid been added? true or false')
        return payload
    payload = dict(
        equipment_type=_ask('Equipment type: dosing_pump, venturi or dosatron'),
        duration_hours=float(_ask('Irrigation duration hours')),
    )
    mode = _ask('Volume basis: batch or area').lower()
    if mode == 'batch':
        payload['final_volume_litres'] = float(
            _ask('FINAL irrigation batch volume L (not stock tank capacity)')
        )
    elif mode == 'area':
        payload['active_area_m2'] = float(_ask('Concurrently irrigated area m2'))
        payload['gross_depth_mm'] = float(_ask('Gross applied irrigation depth mm'))
    else:
        raise DeliveryError('invalid_value', 'choose batch or area')
    payload['channels'] = _json(
        'Channels A/B/acid: each has final_litres_per_stock_litre and available_stock_litres'
    )
    return payload
