# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""JSON and interactive adapters; no standard water, acid grade or pump
model.
"""

from dataclasses import asdict, is_dataclass
import math
import sys

from .delivery_contracts import DeliveryError
from .inputs import loads, read_json, text_without_controls
from .delivery_quantities import VolumeLitres, InjectionRatio, TemperatureCelsius
from .fertilizer_workflow import plan_fertilizer_workflow
from .stock_planning import StockTank
from .calculated_ec import estimate_manufacturer_ec
from .injector_sizing import size_injection_requirements


def serializable(value):
    """The value as plain JSON types; non-finite floats become
    strings.
    """
    if is_dataclass(value):
        return serializable(asdict(value))
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def _check_salt_rows(salts):
    """Each fertilizer row needs an id, a name and an elements map; a row without them used to
    end in a KeyError traceback inside the solver (#417).
    """
    for index, salt in enumerate(salts, 1):
        if not isinstance(salt, dict):
            raise DeliveryError('invalid_type', f'salt {index} must be a fertilizer record.')
        for field in ('id', 'name'):
            value = salt.get(field)
            if not isinstance(value, str) or not value.strip():
                raise DeliveryError(
                    'missing_field', f'salt {index} needs a nonempty string {field}.'
                )
            text_without_controls(value, f'salt {index} {field}')
        if not isinstance(salt.get('elements'), dict):
            raise DeliveryError(
                'missing_field', f'salt {index} needs an elements map of nutrient to percent.'
            )


def recommend_request(payload):
    """Adapt a strict recommendation JSON object to the Python
    nutrient-fit contract.

    Legacy allowIons/allowCarbonates names remain supported, but cannot
    be mixed with their snake-case counterparts. Unknown fields fail
    instead of being ignored.
    """
    from .engine import recommend

    if not isinstance(payload, dict):
        raise DeliveryError('invalid_type', 'Expected a JSON object on stdin.')
    values = dict(payload)
    for old, new in [('allowIons', 'allow_ions'), ('allowCarbonates', 'allow_carbonates')]:
        if old in values:
            if new in values:
                raise DeliveryError('duplicate_field', f'use either {old} or {new}, not both')
            values[new] = values.pop(old)
    unknown = set(values) - {
        'salts',
        'targets',
        'water',
        'allow_ions',
        'allow_carbonates',
        'ridge',
        'maximum_concentrations',
        'max_ammonium_fraction',
    }
    if unknown:
        raise DeliveryError(
            'unknown_field', 'Unsupported recommendation fields: ' + ', '.join(sorted(unknown))
        )
    salts = values.pop('salts', None)
    if not isinstance(salts, list) or not salts:
        raise DeliveryError(
            'missing_field',
            'salts are required. Pass the saved fertilizer rows. '
            'The packaged library is only an example.',
        )
    _check_salt_rows(salts)
    water = values.get('water')
    if water is not None and not isinstance(water, dict):
        raise DeliveryError('invalid_type', 'water must be a map of ion symbol to ppm.')
    maxima = values.get('maximum_concentrations')
    if maxima is not None and not isinstance(maxima, dict):
        raise DeliveryError('invalid_type', 'maximum_concentrations must be a nutrient mg/L map.')
    allow = values.get('allow_ions', [])
    if not isinstance(allow, list) or not all(isinstance(ion, str) for ion in allow):
        raise DeliveryError('invalid_type', 'allowIons must be a list of ion symbols.')
    values['allow_ions'] = set(allow)
    if not isinstance(values.get('allow_carbonates', False), bool):
        raise DeliveryError('invalid_type', 'allowCarbonates must be a JSON boolean.')
    values.setdefault('targets', None)
    return recommend(salts, **values)


def _stock_config(stocks):
    if stocks is not None:
        if not isinstance(stocks, dict):
            raise DeliveryError('invalid_type', 'stocks must be an object')
        stocks = dict(stocks)
        if 'final_litres_per_stock_litre' in stocks:
            stocks['injection_ratio'] = InjectionRatio(stocks.pop('final_litres_per_stock_litre'))
        if 'temperature_c' in stocks:
            stocks['temperature'] = TemperatureCelsius(stocks.pop('temperature_c'))
        if 'tanks' in stocks:
            try:
                stocks['tanks'] = [
                    StockTank(t['id'], VolumeLitres(t['capacity_litres'])) for t in stocks['tanks']
                ]
            except (KeyError, TypeError) as exc:
                raise DeliveryError('invalid_type', 'tanks need id and capacity_litres') from exc
    return stocks


def execute(command, payload):
    """Run one planning command (``workflow``, ``ec`` or ``size``) on a
    JSON payload; raises DeliveryError for an unknown command or
    field.
    """
    if not isinstance(payload, dict):
        raise DeliveryError('invalid_type', 'expected a JSON object')
    if command == 'ratio':
        from .ratio_recipe import plan_ratio_recipe
        from .ratio_search import search_ratio_recipe

        required = {
            'cation_shares',
            'anion_shares',
            'ph',
            'volume_litres',
            'water',
            'water_mass_kg',
        }
        optional = {
            'ph_range',
            'selected_phases',
            'mass_decimals',
            'saturation_margin',
            'uncertainty',
            'stock_dosing',
            'stock_evidence',
            'batch_stability',
            'ph_reagents',
            'products',
            'maximum_concentrations',
            'nutrient_ceiling_reserve',
        }
        search = 'strength_range' in payload
        if search and 'counted_mmol_l' in payload:
            raise DeliveryError('duplicate_strength', 'Choose fixed strength or strength_range')
        if search:
            required = required | {'strength_range', 'ph_range'}
            optional = optional | {'strength_tolerance', 'scan_points'}
        else:
            required = required | {'counted_mmol_l'}
        if set(payload) - required - optional:
            raise DeliveryError('unknown_field', 'Unsupported ratio recipe fields')
        if required - set(payload):
            raise DeliveryError('missing_field', 'Missing ratio recipe fields')
        return search_ratio_recipe(**payload) if search else plan_ratio_recipe(**payload)
    if command == 'ec':
        return estimate_manufacturer_ec(**payload)
    if command == 'size':
        return size_injection_requirements(**payload)
    if command != 'workflow':
        raise DeliveryError('unknown_command', 'expected workflow, ec or size')
    unknown = set(payload) - {
        'salts',
        'targets',
        'water',
        'target_ph',
        'final_volume_litres',
        'stocks',
        'equilibrium',
        'acids',
        'maximum_concentrations',
        'deviation_ranges',
        'remedy_options',
        'max_remedy_evaluations',
    }
    if unknown:
        raise DeliveryError(
            'unknown_field', 'Unsupported workflow fields: ' + ', '.join(sorted(unknown))
        )
    required = ('salts', 'targets', 'water', 'target_ph', 'final_volume_litres')
    missing = [name for name in required if name not in payload]
    if missing:
        raise DeliveryError('missing_field', 'Required inputs: ' + ', '.join(missing))
    if not isinstance(payload['salts'], list) or not payload['salts']:
        raise DeliveryError(
            'missing_field', 'salts must be a nonempty list of explicit product records'
        )
    if not isinstance(payload['targets'], dict):
        raise DeliveryError('invalid_type', 'targets must be a nutrient mg/L map')
    stocks = _stock_config(payload.get('stocks'))
    options = payload.get('remedy_options', ())
    if isinstance(options, (list, tuple)):
        from copy import deepcopy

        options = deepcopy(options)
        for option in options:
            if isinstance(option, dict) and option.get('kind') == 'equipment':
                changes = option.get('changes')
                if isinstance(changes, dict) and changes.get('stocks') is not None:
                    changes['stocks'] = _stock_config(changes['stocks'])
    return plan_fertilizer_workflow(
        payload['salts'],
        payload['targets'],
        payload['water'],
        payload['target_ph'],
        final_volume=VolumeLitres(payload['final_volume_litres']),
        equilibrium=payload.get('equilibrium'),
        acids=payload.get('acids'),
        stocks=stocks,
        maximum_concentrations=payload.get('maximum_concentrations'),
        deviation_ranges=payload.get('deviation_ranges'),
        remedy_options=options,
        max_remedy_evaluations=payload.get('max_remedy_evaluations', 20),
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
