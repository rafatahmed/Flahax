# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Single-product stock solubility from measured data; never a
mixed-stock approval.

A matched product limit takes precedence over a qualified pure
reference and historical data. Keep the original reference.
Compare on a solution basis only, converting water values with
applicable densities.
A value in a unit the check does not know is ``not_checked``.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
import json
from pathlib import Path

from .delivery_contracts import DeliveryError
from .inputs import finite, number

SOLUBILITY_INPUT = 'invalid_solubility_input'


TABLE_PATH = Path(__file__).with_name('data') / 'solubility.json'
SINGLE_SALT = 'single-product check; the mixed tank is not assessed'
SOLUTION_BASIS = (
    'g product/L solution (historical table value, converted at density 1 by its source)'
)
NO_DATA = 'no solubility data'


@dataclass(frozen=True)
class SolubilityRow:
    """One product against its source value: basis and both temperatures
    stated.
    """

    tank: str
    product: str
    stock_g_per_l: float
    limit_g_per_l: float | None
    status: str
    source: str | None
    reason: str | None = None
    basis: str | None = None
    source_temperature_c: float | None = None
    tank_temperature_c: float | None = None
    qualification: dict = field(default_factory=dict)
    mixture_approved: bool = False


def source_concentration_g_per_l(
    value,
    basis,
    *,
    solution_density_g_per_ml=None,
    water_density_g_per_ml=None,
    product_to_solute_mass_ratio=1.0,
):
    """Convert source concentration to product-equivalent g/L of final
    solution.

    Density is mandatory for mass/water bases; no density-one assumption
    is supplied. The explicit product/solute mass ratio handles hydrate
    equivalents. This arithmetic does not establish grade, temperature
    or density applicability.
    """
    value = number(value, 'source concentration', minimum=None, code=SOLUBILITY_INPUT)
    ratio = number(
        product_to_solute_mass_ratio,
        'product/solute mass ratio',
        positive=True,
        code=SOLUBILITY_INPUT,
    )
    if value < 0:
        raise DeliveryError('invalid_solubility_input', 'source concentration must be nonnegative')
    if basis == 'g_per_l_solution':
        result = value * ratio
    else:
        density = number(
            solution_density_g_per_ml, 'solution density', positive=True, code=SOLUBILITY_INPUT
        )
        if basis == 'mass_percent':
            if value > 100:
                raise DeliveryError('invalid_solubility_input', 'mass percent cannot exceed 100')
            fraction = value / 100
        elif basis == 'g_per_100g_water':
            fraction = value / (100 + value)
        elif basis == 'g_per_l_water':
            water_density = number(
                water_density_g_per_ml, 'water density', positive=True, code=SOLUBILITY_INPUT
            )
            denominator = number(
                1000 * water_density + value,
                'water-basis denominator',
                minimum=None,
                code=SOLUBILITY_INPUT,
            )
            fraction = value / denominator
        else:
            raise DeliveryError(
                'invalid_solubility_basis', 'unsupported source concentration basis'
            )
        result = 1000 * density * fraction * ratio
    return number(result, 'converted concentration', minimum=None, code=SOLUBILITY_INPUT)


def kh2po4_reference(stock_g_per_l, temperature_c):
    """Compare pure KH2PO4 in water with the IUPAC point at 25 C.

    Return None at other temperatures. The comparison assumes all
    stock mass is KH2PO4. It cannot qualify a grade or a mixture.
    """
    stock = number(stock_g_per_l, 'stock concentration', code=SOLUBILITY_INPUT)
    temperature = number(temperature_c, 'temperature', minimum=None, code=SOLUBILITY_INPUT)
    if temperature != 25:
        return None
    # SDS 31, p. 215, footnote d: the compiler calculated the KH2PO4
    # mass percentage. The density is for the same saturated solution.
    mass_percent, density = 19.90, 1.147
    limit = source_concentration_g_per_l(
        mass_percent, 'mass_percent', solution_density_g_per_ml=density
    )
    return dict(
        source='IUPAC Solubility Data Series 31 (1988), p. 215',
        temperature_c=temperature,
        mass_percent=mass_percent,
        solution_density_g_per_ml=density,
        solution_limit_g_per_l=limit,
        stock_g_per_l=stock,
        relation='below' if stock < limit else 'above' if stock > limit else 'equal',
    )


def load_solubility_table(path=TABLE_PATH):
    """The historical records, unchanged: product, temperature points
    and source.
    """
    path = Path(path)
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding='utf-8'))


def _points(points):
    if not isinstance(points, (list, tuple)):
        raise DeliveryError('invalid_solubility_table', 'points must be a sequence')
    result = []
    for pair in points:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise DeliveryError(
                'invalid_solubility_table', 'each point must contain temperature and concentration'
            )
        t, g = (
            number(pair[0], 'temperature', minimum=None, code=SOLUBILITY_INPUT),
            number(pair[1], 'concentration', minimum=None, code=SOLUBILITY_INPUT),
        )
        if g < 0 or any(t == old[0] for old in result):
            raise DeliveryError(
                'invalid_solubility_table', 'negative concentration or duplicate temperature'
            )
        result.append((t, g))
    return sorted(result)


def limit_at(points, temperature_c):
    """Algebraic linear interpolation of a point list; the stock check
    does not use it.
    """
    temperature_c = number(temperature_c, 'temperature', minimum=None, code=SOLUBILITY_INPUT)
    points = _points(points)
    for temperature, concentration in points:
        if temperature_c == temperature:
            return concentration
    for (t0, g0), (t1, g1) in zip(points, points[1:]):
        if t0 < temperature_c < t1:
            weight = (temperature_c - t0) / (t1 - t0)
            return number(
                (1 - weight) * g0 + weight * g1,
                'interpolated concentration',
                minimum=None,
                code=SOLUBILITY_INPUT,
            )
    return None


def _volume_basis(basis):
    """Identify the reference litre only for supported labels."""
    if basis == SOLUTION_BASIS:
        return 'solution'
    text = ' '.join(str(basis).casefold().replace('_', ' ').split())
    for prefix in ('g product/l ', 'g/l ', 'g per l '):
        if text.startswith(prefix):
            text = text.removeprefix(prefix)
            break
    if text == 'water':
        return 'water'
    return 'solution' if text in ('solution', 'stock solution') else None


def _catalogue_source(record):
    """(g/L, basis, source temperature, reason) from
    ``physicalProperties.waterSolubility``.

    ``None`` when the record holds no such value; a ``None`` g/L with a
    reason when it is unusable.
    """
    data = (record.get('physicalProperties') or {}).get('waterSolubility')
    if not isinstance(data, Mapping):
        return None
    value, unit, temperature = data.get('value'), data.get('unit'), data.get('temperatureC')
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not finite(value)
        or value < 0
    ):
        return None, None, None, 'unusable solubility value'
    basis = str(data.get('basis') or '')
    if unit == 'g/L':
        if not _volume_basis(basis):
            basis = 'g/L (volume basis unspecified by source)'
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not finite(temperature)
        ):
            temperature = None
        return float(value), basis, temperature, None
    return None, None, None, 'unsupported solubility unit'


def _table_source(record, temperature_c):
    """The historical point nearest the tank temperature (the lower one
    on a tie); no blending.
    """
    t, g = min(_points(record.get('points')), key=lambda p: (abs(p[0] - temperature_c), p[0]))
    return g, SOLUTION_BASIS, t, None


def catalogue_product(products, product_id, name):
    """Use names only for records without IDs. Never borrow another ID."""
    matches = [
        p
        for p in products
        if product_id is not None and p.get('id') is not None and str(p['id']) == str(product_id)
    ]
    if not matches:
        matches = [p for p in products if p.get('name') == name]
        if any(p.get('id') is not None for p in matches):
            raise DeliveryError(SOLUBILITY_INPUT, f'Product ID mismatch for {name}')
    if len(matches) > 1:
        raise DeliveryError(SOLUBILITY_INPUT, f'Ambiguous solubility records for {name}')
    return next(iter(matches), None)


def _source_label(record):
    source = (record.get('physicalProperties') or {}).get('source') or {}
    if not isinstance(source, Mapping):
        raise DeliveryError(SOLUBILITY_INPUT, 'Invalid source for product physical properties')
    return f'{source.get("organization", "catalogue")}, {source.get("title", "catalogue data")}'


def _pure_source(own):
    """Require a sourced declaration for this product, never a name match."""
    props = own.get('physicalProperties') or {}
    if 'kh2po4Equivalence' not in props:
        return None
    declaration = props['kh2po4Equivalence']
    if (
        not isinstance(declaration, Mapping)
        or set(declaration) != {'productId', 'pureKH2PO4', 'source'}
        or not isinstance(own.get('id'), str)
        or not own['id'].strip()
        or declaration['productId'] != own['id']
        or own.get('identityId') != 'idn-monopotassium-phosphate'
        or own.get('formula') != 'KH2PO4'
        or declaration['pureKH2PO4'] is not True
        or not isinstance(declaration['source'], str)
        or not declaration['source'].strip()
    ):
        raise DeliveryError(SOLUBILITY_INPUT, 'Invalid KH2PO4 equivalence for this product')
    return declaration['source'].strip()


def select_product_limit(own, stock, temperature, *, tank, name, table=None):
    """Resolve one stock comparison before any preparation decision.

    A matched supplier value takes precedence. Pure-salt evidence
    requires an explicit declaration. The historical density-one
    estimate for KH2PO4 cannot establish an exceedance.
    """
    value = basis = source = source_t = None
    reason = NO_DATA
    reference = {}
    if own and not isinstance(own.get('physicalProperties') or {}, Mapping):
        raise DeliveryError(SOLUBILITY_INPUT, 'Invalid product physical properties')
    catalogue = _catalogue_source(own) if own else None
    pure_source = _pure_source(own) if own else None
    if catalogue is not None:
        value, basis, source_t, why = catalogue
        source = _source_label(own)
        if why:
            reason = f'{NO_DATA}: {why}'
        if own.get('id') is not None:
            reference = own['physicalProperties']['waterSolubility']

    comparison = None
    if pure_source or (
        own
        and own.get('id') == 'cmbpfudl900nsq8z98470qom2'
        and own.get('identityId') == 'idn-monopotassium-phosphate'
        and own.get('formula') == 'KH2PO4'
    ):
        comparison = kh2po4_reference(stock, temperature)

    def assess():
        return assess_stock_limit(
            stock,
            value,
            basis,
            None if source_t is None else (source_t, source_t),
            temperature,
            reference,
            source_temperature_c=source_t,
        )

    status, evidence = assess()
    if pure_source and comparison and not evidence['verified']:
        original = dict(reference)
        original_source = source
        value = comparison['solution_limit_g_per_l']
        source_t = comparison['temperature_c']
        source = comparison['source']
        basis = 'g product/L solution'
        status, evidence = assess()
        evidence.update(
            limit_id='iupac-sds31-p215',
            equivalence_source=pure_source,
            catalogue_reference=original,
            catalogue_source=original_source,
        )
    elif value is None and table is not None:
        value, basis, source_t, _ = _table_source(table, temperature)
        source = table['source']
        status, evidence = assess()
        # A historical point keyed by name cannot establish density
        # or equivalence for a particular KH2PO4 product.
        if table['product'] == 'Potassium Monobasic Phosphate':
            status = 'not_comparable'
            evidence.update(verified=False, solution_limit_g_per_l=None)
            evidence['unverified'].insert(0, 'saturated solution density')
    elif (
        own
        and own.get('formula') == 'KH2PO4'
        and value is not None
        and not evidence['temperature_matched']
    ):
        status = 'not_comparable'
        evidence['solution_limit_g_per_l'] = None
    if comparison:
        evidence['pure_kh2po4'] = comparison
    if value is not None:
        reason = {
            'exceeds': 'above_single_product_limit',
            'ok': 'within_single_product_limit',
            'not_comparable': 'no_comparable_solution_limit',
        }[status]
    return SolubilityRow(
        tank, name, stock, value, status, source, reason, basis, source_t, temperature, evidence
    )


def check_stock_solubility(
    tanks, ratio, temperature_c, *, table=None, product_grades=None, products=None
):
    """Compare stock and product limits per litre of solution.

    Prefer qualified product evidence to a historical point.
    Keep the raw limit and basis even when they are not comparable.
    Product grades never select a value. No row approves a mixture.
    """
    ratio = number(ratio, 'injection ratio', positive=True, code=SOLUBILITY_INPUT)
    temperature = number(temperature_c, 'temperature', minimum=None, code=SOLUBILITY_INPUT)
    grades = {} if product_grades is None else product_grades
    if not isinstance(grades, Mapping):
        raise DeliveryError('invalid_solubility_input', 'product grades must be a mapping')
    rows = load_solubility_table() if table is None else table
    if not isinstance(rows, (list, tuple)):
        raise DeliveryError('invalid_solubility_table', 'table must be a sequence')
    records = {}
    for record in rows:
        if (
            not isinstance(record, Mapping)
            or not isinstance(record.get('product'), str)
            or not record['product'].strip()
            or record['product'] in records
            or not isinstance(record.get('source'), str)
            or not record['source'].strip()
        ):
            raise DeliveryError(
                'invalid_solubility_table', 'records need unique product names and sources'
            )
        if not _points(record.get('points')):
            raise DeliveryError('invalid_solubility_table', 'a record needs at least one point')
        records[record['product']] = record
    items = products.values() if isinstance(products, Mapping) else products
    catalogue = [p for p in items or () if isinstance(p, Mapping)]
    found = []
    for tank in tanks:
        for product in tank.products:
            dose = number(
                product.grams_per_litre, 'product dose', minimum=None, code=SOLUBILITY_INPUT
            )
            if dose < 0:
                raise DeliveryError('invalid_solubility_input', 'product dose must be nonnegative')
            stock = number(
                dose * ratio, 'stock concentration', minimum=None, code=SOLUBILITY_INPUT
            )
            own = catalogue_product(catalogue, getattr(product, 'product_id', None), product.name)
            table_name = own.get('name', product.name) if own else product.name
            found.append(
                select_product_limit(
                    own,
                    stock,
                    temperature,
                    tank=tank.name,
                    name=product.name,
                    table=records.get(table_name),
                )
            )
    return found


def qualify_single_product(
    status, source_range_c, tank_temperature_c, basis, *, source_temperature_c=None
):
    """What one product's solubility verdict does and does not establish
    (D5, D6, Q21, Q23). The batch report and the stock-planning API both
    qualify through this function, so they cannot disagree.

    Every verdict is a single-product value, never a mixed-stock result.
    ``source_range_c`` is the ``(low, high)`` temperature range the value
    was recorded over (a single point is ``(t, t)``); ``None`` when it is
    not stated. The value is used as recorded, without extrapolation. It
    is ``verified`` only when a value exists, the tank temperature lies in
    the recorded range and the solution limit is comparable. Anything
    else is named in ``unverified``.
    """
    unverified = []
    matched = None
    if status == 'not_checked':
        unverified.append('solubility value')
    else:
        if source_range_c is None:
            unverified.append('temperature')
        else:
            matched = source_range_c[0] <= tank_temperature_c <= source_range_c[1]
            if not matched:
                unverified.append('temperature')
        volume = _volume_basis(basis)
        if volume == 'water':
            unverified.append('water conversion')
        elif not volume:
            unverified.append('concentration basis')
    verified = not unverified
    unverified.append('mixture')
    return dict(
        scope='single_product',
        verified=verified,
        temperature_matched=matched,
        source_temperature_c=source_temperature_c,
        source_temperature_range_c=None if source_range_c is None else list(source_range_c),
        tank_temperature_c=tank_temperature_c,
        basis=basis or None,
        unverified=unverified,
    )


def assess_stock_limit(
    stock, value, basis, source_range, temperature, reference, *, source_temperature_c=None
):
    """Compare g/L of finished stock with a product-specific reference.

    Water densities and saturated solution densities belong to the
    reference itself, never to the powder or the irrigation water.
    """
    evidence = qualify_single_product(
        'not_checked' if value is None else 'ok',
        source_range,
        temperature,
        basis,
        source_temperature_c=source_temperature_c,
    )
    limit = value if _volume_basis(basis) == 'solution' else None
    if 'water conversion' in evidence['unverified'] and evidence['temperature_matched']:
        solution = reference.get('solutionDensityGPerMl')
        water = reference.get('waterDensityGPerMl')
        if solution is not None and water is not None:
            limit = source_concentration_g_per_l(
                value,
                'g_per_l_water',
                solution_density_g_per_ml=solution,
                water_density_g_per_ml=water,
            )
            evidence.update(solution_density_g_per_ml=solution, water_density_g_per_ml=water)
            evidence['unverified'].remove('water conversion')
            evidence['verified'] = True
    evidence.update(source_limit_g_per_l=value, solution_limit_g_per_l=limit)
    if limit is None:
        return ('not_checked' if value is None else 'not_comparable'), evidence
    return ('exceeds' if stock > limit else 'ok'), evidence


def unverified_temperature_note(rows, temperature_c):
    """One sentence naming the products whose solubility value is not
    verified at the tank temperature, or None when every checked value is.
    """
    named = []
    for row in rows:
        if 'temperature' not in row.qualification.get('unverified', ()):
            continue
        source = row.source_temperature_c
        recorded = 'source temperature not stated' if source is None else f'{source:g} °C'
        named.append(f'{row.product} ({recorded})')
    if not named:
        return None
    return (
        f'Single-product solubility is not verified at {temperature_c:g} °C for '
        f'{", ".join(dict.fromkeys(named))}. Values are used as recorded, without extrapolation.'
    )


def unverified_basis_note(rows):
    """Name products for which the reference litre is unspecified."""
    names = dict.fromkeys(
        row.product
        for row in rows
        if 'concentration basis' in row.qualification.get('unverified', ())
    )
    if not names:
        return None
    return (
        f'The solubility source does not state the concentration basis for {", ".join(names)}. '
        'The recorded g/L value does not specify whether the litre refers to water or solution.'
    )


def exceeds_message(row, temperature_c):
    """Describe a single-product exceedance, without claiming mixture
    dissolution failure.
    """
    if row.status != 'exceeds' or row.limit_g_per_l is None:
        raise DeliveryError(
            'unqualified_solubility_limit', 'only single-product exceedances have this message'
        )
    source_t = (
        'source temperature not stated'
        if row.source_temperature_c is None
        else f'{row.source_temperature_c:g} °C source'
    )
    converted = row.qualification.get('solution_limit_g_per_l')
    detail = (
        f'{converted:.4g} g/L solution from '
        if 'water_density_g_per_ml' in row.qualification
        else ''
    )
    return (
        f'{row.product} exceeds the recorded single-product limit in tank {row.tank}: '
        f'{row.stock_g_per_l:.4g} g/L needed, '
        f'{detail}{row.limit_g_per_l:.4g} g/L ({row.basis}; '
        f'{source_t}, tank at {temperature_c:g} °C); '
        'mixture solubility is not established'
    )
