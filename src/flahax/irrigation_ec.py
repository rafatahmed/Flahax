# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""EXPERIMENTAL: speciation-based irrigation EC from McCleskey et al.
(2012).

Source: McCleskey, Nordstrom, Ryan, Ball (2012) Geochim. Cosmochim. Acta
77, 369-382, Table 1 (Eq. 8 parameters), shipped in
data/conductivity_mccleskey2012.json and pinned by SHA-256. This module
holds the coefficient loader, the ionic molal conductivity and EC25 from
speciated analytical totals. Units are mS kg cm-1 mol-1 x mol/kgw (no
density conversion). H2PO4- and HPO4-2 use a supplementary 25 C block in
the same file, fitted to Pethybridge, Talbot and House (2006) Table III
by tools/fit_phosphate_conductivity.py (decision O1). Not validated for
concentrated nutrient solutions; every result carries QUALIFIER.
"""

import copy
import hashlib
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache

import json

from .aqueous_model import AqueousResult, chemistry, solve
from .calculated_ph import calculate_equilibrium_ph
from .delivery_contracts import DeliveryError
from .equilibrium_delivery import EquilibriumPhPlan
from .float_sum import float_sum
from .inputs import finite
from .materials import IDENTITIES_SHA256, ResolvedMaterial, material_audit_entry, resolve_material
from .measured_water import BalancedWaterAnalysis
from .product_conversion import catalogue_dose_contributions, catalogue_dose_totals
from .package_data import read_bytes

_RESOURCE = 'data/conductivity_mccleskey2012.json'
_RAW = read_bytes(_RESOURCE)
COEFFICIENTS_SHA256 = hashlib.sha256(_RAW).hexdigest()


@lru_cache(maxsize=1)
def _load():
    return json.loads(_RAW.decode('utf-8'))


def load_conductivity_coefficients() -> dict:
    """Return the cached McCleskey 2012 Table 1 data and supplementary
    block (treat as read-only).
    """
    return _load()


@lru_cache(maxsize=1)
def _supplementary():
    """Supplementary 25 C ion rows (decision O1); the species name is
    the ion name.
    """
    block = _load().get('supplementary', {})
    return {
        ion: row for ion, row in block.items() if isinstance(row, dict) and 'lambda0_25c' in row
    }


@lru_cache(maxsize=1)
def _coverage():
    """FlahaX species name -> conductivity ion: McCleskey Table 1, then supplementary."""
    return {**_load()['species_map'], **{ion: ion for ion in _supplementary()}}


def covered_species() -> frozenset:
    """FlahaX aqueous species names with a Table 1 or supplementary (25
    C) coefficient.
    """
    return frozenset(_coverage())


def ionic_molal_conductivity(
    ion: str, ionic_strength: float, temperature_c: float = 25.0
) -> float:
    """Eq. 8: lambda = lambda0(T) - A(T)*sqrt(I)/(1 + B*sqrt(I)), T in C.

    Supplementary ions (H2PO4-, HPO4-2) have 25 C coefficients only; any
    other temperature raises temperature_outside_reference. Strength
    above the recorded phosphate fit maximum raises
    ionic_strength_outside_phosphate_fit. Zero remains available for the
    fitted infinite-dilution coefficient. A strength or temperature where
    the fitted equation gives a negative or non-finite value raises
    invalid_value.
    """
    row = _load()['ions'].get(ion) if isinstance(ion, str) else None
    extra = _supplementary().get(ion) if isinstance(ion, str) and row is None else None
    if row is None and extra is None:
        raise DeliveryError(
            'unknown_ion', f'no McCleskey 2012 Table 1 or supplementary coefficient for {ion!r}'
        )
    for name, v in (('ionic_strength', ionic_strength), ('temperature_c', temperature_c)):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not finite(v):
            raise DeliveryError('invalid_value', f'{name} must be a finite number')
    if ionic_strength < 0:
        raise DeliveryError('invalid_value', 'ionic_strength must be >= 0')
    root = math.sqrt(ionic_strength)
    if extra is not None:
        if temperature_c != 25:
            raise DeliveryError(
                'temperature_outside_reference',
                f'supplementary coefficient for {ion!r} is for 25 C only',
            )
        if ionic_strength > _load()['supplementary']['fit']['max_ionic_strength']:
            raise DeliveryError(
                'ionic_strength_outside_phosphate_fit',
                'supplementary phosphate coefficient exceeds its recorded fit domain',
            )
        return extra['lambda0_25c'] - extra['A_25c'] * root / (1 + extra['B'] * root)
    t = float(temperature_c)

    def poly(c):
        return c[0] * t * t + c[1] * t + c[2]

    value = poly(row['lambda0']) - poly(row['A']) * root / (1 + row['B'] * root)
    if not finite(value) or value < 0:
        raise DeliveryError(
            'invalid_value',
            f'the fitted equation gives no physical conductivity for {ion!r} at ionic strength '
            f'{ionic_strength!r} and {temperature_c!r} C',
        )
    return value


QUALIFIER = (
    'Model: McCleskey et al. (2012); its reported accuracy (-0.7 ± 5 %) is for natural waters, '
    'not fertilizer solutions. Measure EC after mixing.'
)
MODEL_VERSION = 'irrigation-ec-mccleskey2012-m2b-experimental'
CONDUCTIVITY_UNITS = 'mS kg cm-1 mol-1 x mol/kgw'
_REPORTING_TOLERANCE = 1e-12
# Assumed molar conductivity per unit charge, mS kg cm-1 mol-1; not a
# proven physical bound. It sets the high end of the range for species
# without a coefficient, phosphate beyond its fit domain and charge the
# recorded ions do not carry.
LAMBDA_MAX_PER_CHARGE = 80.0
# Phosphate beyond its fit domain keeps its own, tighter bound: at finite ionic strength an
# ion conducts no more than at infinite dilution. Limiting conductivity per charge at 25 C,
# same units: H2PO4- 36 and HPO4-2 114 / 2 = 57 (CRC Handbook of Chemistry and Physics,
# "Ionic Conductivity and Diffusion at Infinite Dilution"; the same table gives sulfate,
# 80.0 per charge, which is where LAMBDA_MAX_PER_CHARGE comes from).
PHOSPHATE_LIMITING_PER_CHARGE = {'H2PO4-': 36.0, 'HPO4-2': 57.0}
_CORE_AUDIT_KEYS = frozenset(
    (
        'temperature_reference_c',
        'ph_mode',
        'ph',
        'phase_policy',
        'phases',
        'carbon_boundary',
        'chemistrySha256',
        'coefficientsSha256',
        'equation',
        'speciesMappingVersion',
        'conductivity_units',
        'unit_conversions',
        'solver_iterations',
        'charge_balance',
        'model',
        'uncovered_bound_ms_cm',
        'lambda_max_per_charge',
        'supplementaryCoefficients',
        'phosphate_fit_max_ionic_strength',
        'phosphate_interpolation',
    )
)


@dataclass(frozen=True)
class IrrigationECResult:
    """EXPERIMENTAL irrigation EC25 result; see
    calculate_ec_from_totals.

    ``ec25_range_ms_cm`` is (low, high): low sums the species with a
    coefficient and high adds the bound of those without. ``ec25_ms_cm``
    is the single estimate only when low equals high; there is no
    midpoint. Numerical, input and model uncertainty are separately
    reported as unquantified; absence of a quantified uncertainty is
    never zero uncertainty.
    """

    status: str
    ec25_ms_cm: float | None
    known_species_subtotal_ms_cm: float | None
    contributions_ms_cm: dict
    transport_numbers: dict
    missing_species: tuple
    unrecorded_counterions_eq_per_kgw: float | None
    assay_charge_residual: dict
    reason: str | None
    ph: float | None
    ionic_strength: float | None
    precipitated_molal: dict
    warnings: tuple
    audit: dict
    qualifier: str = field(default=QUALIFIER)
    bounded: bool = False
    ec25_range_ms_cm: tuple | None = None
    uncertainty_ms_cm: float | None = None
    uncovered_bound_ms_cm: float | None = None
    uncertainty_components: dict = field(
        default_factory=lambda: {
            'numerical': {'status': 'not_quantified', 'bound_ms_cm': None},
            'input': {'status': 'not_propagated', 'bound_ms_cm': None},
            'model': {'status': 'not_validated', 'bound_ms_cm': None},
        }
    )


@lru_cache(maxsize=1)
def _chemistry_sha256():
    return hashlib.sha256(read_bytes('data/chemistry_25c.json')).hexdigest()


@lru_cache(maxsize=1)
def _charges():
    return {r['name']: r['charge'] for r in chemistry()['aqueous']}


def _is_number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and finite(value)


def _require_id(value, name):
    if not isinstance(value, str) or not value.strip():
        raise DeliveryError('missing_field', f'{name} must be a nonempty string')


def _validate_request(
    *,
    ph_mode,
    ph,
    phase_policy,
    phases,
    temperature_c,
    carbon_boundary,
    assay_residual_eq,
    assay_residual_percent=None,
):
    """Validate mode inputs; return (phases tuple, not_supported reason
    or None).

    Invalid input raises DeliveryError. Temperature and carbon boundary
    outside the M1 scope are not errors: they return a not_supported
    reason, checked before any solve.
    """
    if ph_mode == 'calculated':
        if ph is not None:
            raise DeliveryError('invalid_ph_input', "ph_mode='calculated' takes no supplied pH")
    elif ph_mode == 'supplied':
        if not _is_number(ph) or not 0 <= ph <= 14:
            raise DeliveryError(
                'invalid_ph_input', "ph_mode='supplied' needs a finite pH in [0, 14]"
            )
    else:
        raise DeliveryError('invalid_ph_input', "ph_mode must be 'calculated' or 'supplied'")
    if (
        isinstance(phases, (str, bytes))
        or not isinstance(phases, Sequence)
        or not all(isinstance(phase, str) for phase in phases)
    ):
        raise DeliveryError('invalid_phase_policy', 'phases must be a sequence of phase names')
    phases = tuple(phases)
    if not (
        phase_policy == 'dissolved' and phases == () or phase_policy == 'equilibrated' and phases
    ):
        raise DeliveryError(
            'invalid_phase_policy',
            "phase_policy 'dissolved' needs phases=(); 'equilibrated' needs a nonempty phase list",
        )
    if not _is_number(assay_residual_eq):
        raise DeliveryError('invalid_value', 'assay charge residual must be a finite number')
    if assay_residual_percent is not None and not _is_number(assay_residual_percent):
        raise DeliveryError(
            'invalid_value', 'assay charge residual percent must be a finite number'
        )
    if not _is_number(temperature_c):
        raise DeliveryError('invalid_value', 'temperature_c must be a finite number')
    if temperature_c != 25:
        return phases, 'temperature_outside_reference'
    if carbon_boundary != 'closed':
        return phases, 'unsupported_carbon_boundary'
    return phases, None


def _audit(
    *,
    ph_mode,
    ph,
    phase_policy,
    phases,
    carbon_boundary,
    state,
    audit_inputs,
    uncovered_bound=None,
    supplementary_used=False,
):
    inputs = dict(audit_inputs or {})
    clash = sorted(_CORE_AUDIT_KEYS & set(inputs))
    if clash:
        raise DeliveryError(
            'invalid_audit_inputs', f'audit_inputs may not override model keys: {clash}'
        )
    data = _load()
    audit = {
        'temperature_reference_c': 25,
        'ph_mode': ph_mode,
        'ph': ph,
        'phase_policy': phase_policy,
        'phases': tuple(phases),
        'carbon_boundary': carbon_boundary,
        'solution_id': inputs.pop('solution_id', None),
        'chemistrySha256': _chemistry_sha256(),
        'coefficientsSha256': COEFFICIENTS_SHA256,
        'equation': data['model_id'],
        'speciesMappingVersion': data['species_mapping_version'],
        'conductivity_units': CONDUCTIVITY_UNITS,
        'unit_conversions': [],
        'solver_iterations': state.iterations if state is not None else None,
        'charge_balance': state.charge_balance if state is not None else None,
        'model': MODEL_VERSION,
        'uncovered_bound_ms_cm': uncovered_bound,
        'lambda_max_per_charge': LAMBDA_MAX_PER_CHARGE if uncovered_bound is not None else None,
        # Decision O1: set when a supplementary (Pethybridge 2006 fit)
        # ion contributes; the fit's data reach only this ionic
        # strength.
        'supplementaryCoefficients': supplementary_used,
        'phosphate_fit_max_ionic_strength': data['supplementary']['fit']['max_ionic_strength']
        if supplementary_used
        else None,
    }
    audit.update(inputs)
    return audit


def _not_supported_unsolved(
    reason,
    *,
    ph_mode,
    ph,
    phase_policy,
    phases,
    carbon_boundary,
    assay_residual_eq,
    assay_residual_percent,
    audit_inputs,
):
    return IrrigationECResult(
        status='not_supported',
        ec25_ms_cm=None,
        known_species_subtotal_ms_cm=None,
        contributions_ms_cm={},
        transport_numbers={},
        missing_species=(),
        unrecorded_counterions_eq_per_kgw=None,
        assay_charge_residual={'eq_per_kgw': assay_residual_eq, 'percent': assay_residual_percent},
        reason=reason,
        ph=ph,
        ionic_strength=None,
        precipitated_molal={},
        warnings=(),
        audit=_audit(
            ph_mode=ph_mode,
            ph=ph,
            phase_policy=phase_policy,
            phases=phases,
            carbon_boundary=carbon_boundary,
            state=None,
            audit_inputs=audit_inputs,
        ),
    )


# Eiberweiser (2013), Tables A.1 and A.2, first measured rows.
# (I in mol/kgw, lower and upper effective conductivities). Reproduce
# with tools.fit_phosphate_conductivity.extension_anchors. These are
# residual intervals, not measured single-ion transport coefficients.
_PHOSPHATE_ANCHORS = {
    'H2PO4-': (0.050518652058762256, 24.3645564407267, 25.753538605575923),
    'HPO4-2': (0.08133549203074932, 82.26481575362423, 98.81926147915466),
}


def _phosphate_interpolation(strength, missing, low, high):
    """Replace only eligible allowances in a separate EC scenario.

    Interpolate each endpoint in the dilute fit's damped sqrt(I)
    coordinate. The caller supplies only states above that fit.
    """
    start = _load()['supplementary']['fit']['max_ionic_strength']
    intervals = {}
    limits = {}
    for species in missing:
        ion = species['name']
        if ion not in _PHOSPHATE_ANCHORS:
            continue
        stop, lower, upper = _PHOSPHATE_ANCHORS[ion]
        if strength > stop:
            continue
        damping = _supplementary()[ion]['B']
        # Ratio of differences of x/(1+B*x), x = sqrt(I).
        x, a, b = math.sqrt(strength), math.sqrt(start), math.sqrt(stop)
        fraction = (x - a) / (b - a) * ((1 + damping * b) / (1 + damping * x))
        base = ionic_molal_conductivity(ion, start)
        molal = species['molal']
        left = molal * (base + fraction * (lower - base))
        right = molal * (base + fraction * (upper - base))
        intervals[ion] = (left, right)
        limits[ion] = stop
        low += left
        high += right - PHOSPHATE_LIMITING_PER_CHARGE[ion] * abs(species['charge']) * molal
    if not intervals:
        return None
    return {
        'model': 'pethybridge2006-eiberweiser2013-v1',
        'status': 'experimental',
        'qualification': (
            'Sensitivity only. Two independent disodium phosphate readings exceeded '
            'the experimental range. One also exceeded the primary range.'
        ),
        'max_ionic_strength': limits,
        'contributions_ms_cm': intervals,
        'ec25_range_ms_cm': (low, high),
    }


def _ec_from_state(
    state: AqueousResult,
    *,
    ph_mode,
    phase_policy,
    phases,
    assay_residual_eq,
    assay_residual_percent,
    audit_inputs,
) -> IrrigationECResult:
    """EXPERIMENTAL: EC25 from an already-solved 25 C, closed-carbon
    state.

    The caller has validated the mode inputs (see _validate_request).
    Status order: phosphate fit applicability, O5 assay gate, then
    unrecorded counterions. Missing material species prevent a total
    prediction even if other gates pass. Supersaturation and
    incomplete-coverage warnings survive rejection.
    """
    charges = _charges()
    species_map = _coverage()
    supplementary = _supplementary()
    strength = state.ionic_strength
    equivalents = float_sum(
        abs(charges[n]) * m for n, m in state.species.items() if charges.get(n)
    )
    if assay_residual_percent is not None:
        percent = assay_residual_percent
    else:
        percent = 100 * assay_residual_eq / equivalents if equivalents else 0.0
    supplementary_used = any(
        state.species.get(name, 0.0) > _REPORTING_TOLERANCE for name in supplementary
    )
    outside_fit = (
        supplementary_used and strength > _load()['supplementary']['fit']['max_ionic_strength']
    )
    contributions, missing = {}, []
    for name in sorted(state.species):
        molal, charge = state.species[name], charges.get(name, 0)
        if not charge or molal <= _REPORTING_TOLERANCE:
            continue
        if name in species_map and not (outside_fit and name in supplementary):
            contributions[name] = ionic_molal_conductivity(species_map[name], strength) * molal
        else:
            missing.append({'name': name, 'charge': charge, 'molal': molal})
    warnings = ()
    if phase_policy == 'dissolved':
        warnings = tuple(
            f'{phase} supersaturated (SI {si:.3f}); no kinetic interpretation'
            for phase, si in sorted(state.saturation_indices.items())
            if si > 0
        )
    # Charge the recorded ions do not carry (a supplied pH leaves it
    # unbalanced) conducts too.
    unrecorded = None
    excess = state.charge_balance - assay_residual_eq
    if ph_mode == 'supplied' and abs(excess) > max(1e-12, 0.001 * equivalents):
        unrecorded = excess
    low = float_sum(contributions.values())
    bound = float_sum(
        PHOSPHATE_LIMITING_PER_CHARGE.get(s['name'], LAMBDA_MAX_PER_CHARGE)
        * abs(s['charge'])
        * s['molal']
        for s in missing
    )
    if unrecorded is not None:
        bound += LAMBDA_MAX_PER_CHARGE * abs(unrecorded)
    status, reason = ('range', None) if bound > 0 else ('estimated', None)
    if missing:
        warnings += (
            'Species without a conductivity coefficient are bounded at '
            f'{LAMBDA_MAX_PER_CHARGE:g} per charge: the EC is a range.',
        )
    if outside_fit:
        warnings += (
            'Phosphate conductivity is beyond its recorded fit domain; those species are bounded '
            'at their limiting conductivity.',
        )
    if unrecorded is not None:
        warnings += ('Charge the recorded ions do not carry is bounded the same way.',)
    high = low + bound
    if status == 'estimated':
        ec = low
        transport = {n: c / low for n, c in contributions.items()} if ec else {}
    else:
        ec, transport = None, {}
    result = IrrigationECResult(
        status=status,
        ec25_ms_cm=ec,
        known_species_subtotal_ms_cm=low if status == 'range' else None,
        contributions_ms_cm=contributions,
        transport_numbers=transport,
        bounded=status == 'range',
        ec25_range_ms_cm=(low, high),
        uncertainty_ms_cm=None,
        uncovered_bound_ms_cm=bound if status == 'range' else None,
        missing_species=tuple(missing),
        unrecorded_counterions_eq_per_kgw=unrecorded,
        assay_charge_residual={'eq_per_kgw': assay_residual_eq, 'percent': percent},
        reason=reason,
        ph=state.ph,
        ionic_strength=strength,
        precipitated_molal={p: v for p, v in state.precipitated.items() if v > 0},
        warnings=warnings,
        audit=_audit(
            ph_mode=ph_mode,
            ph=state.ph,
            phase_policy=phase_policy,
            phases=phases,
            carbon_boundary='closed',
            state=state,
            audit_inputs=audit_inputs,
            uncovered_bound=bound if status == 'range' else None,
            supplementary_used=supplementary_used,
        ),
    )
    if outside_fit:
        scenario = _phosphate_interpolation(strength, missing, low, high)
        if scenario is not None:
            result.audit['phosphate_interpolation'] = scenario
    return result


def calculate_ec_from_totals(
    totals_molal: Mapping[str, float],
    *,
    solution_id: str,
    ph_mode: str,
    ph: float | None = None,
    phase_policy: str,
    phases: Sequence[str] = (),
    carbon_boundary: str = 'closed',
    temperature_c: float = 25.0,
    assay_charge_residual_eq_per_kgw: float = 0.0,
    assay_charge_residual_percent: float | None = None,
    audit_inputs: Mapping | None = None,
    residual_charge_eq_per_kgw: float = 0.0,
) -> IrrigationECResult:
    """EXPERIMENTAL: irrigation EC25 (mS/cm) from analytical totals in
    mol/kgw.

    In ``ph_mode='calculated'`` the pH solve reproduces
    ``residual_charge_eq_per_kgw``, the charge the measured water
    carries that no ion accounts for, instead of forcing zero.

    kappa25 = sum(lambda_i(25 C, I) * m_i) over charged species of one speciation
    (McCleskey 2012 Eq. 8) gives the low end. The high end adds |z| * 80 * m for each charged
    species without a coefficient (``missing_species``), for H2PO4- /
    HPO4-2 beyond the recorded fit ionic strength (Pethybridge et al.
    2006 Table III, data to I = 0.014) and for the charge a supplied pH
    leaves unbalanced. The result is never refused for these: status
    'estimated' (low equals high, ``ec25_ms_cm`` is that value) or
    'range' (``ec25_ms_cm`` is None; ``ec25_range_ms_cm`` is (low,
    high); no midpoint). Only a state the activity model cannot solve
    returns 'not_supported'; invalid input raises DeliveryError. The
    assay residual is reported in ``assay_charge_residual`` (the
    declared-form percent when ``assay_charge_residual_percent`` is
    given, otherwise the residual over the speciated absolute
    equivalents) and never changes the status. The audit retains
    supplementaryCoefficients and phosphate_fit_max_ionic_strength.
    Above the dilute fit, audit['phosphate_interpolation'] reports a
    separate experimental EC range where Eiberweiser anchors apply.
    It never replaces the reported range or supplies a point estimate.
    Accuracy on fertilizer mixtures has not been established. The factor
    80 is an assumed allowance; the range is not a confidence interval
    or a guaranteed physical bound.
    """
    _require_id(solution_id, 'solution_id')
    phases, reason = _validate_request(
        ph_mode=ph_mode,
        ph=ph,
        phase_policy=phase_policy,
        phases=phases,
        temperature_c=temperature_c,
        carbon_boundary=carbon_boundary,
        assay_residual_eq=assay_charge_residual_eq_per_kgw,
        assay_residual_percent=assay_charge_residual_percent,
    )
    if not _is_number(residual_charge_eq_per_kgw):
        raise DeliveryError('invalid_value', 'residual_charge must be finite (signed eq/kg water)')
    if audit_inputs is not None and not isinstance(audit_inputs, Mapping):
        raise DeliveryError('invalid_audit_inputs', 'audit_inputs must be a mapping')
    inputs = {**(audit_inputs or {}), 'solution_id': solution_id}
    common = dict(
        ph_mode=ph_mode,
        phase_policy=phase_policy,
        phases=phases,
        assay_residual_eq=assay_charge_residual_eq_per_kgw,
        assay_residual_percent=assay_charge_residual_percent,
        audit_inputs=inputs,
    )
    if reason is not None:
        return _not_supported_unsolved(reason, ph=ph, carbon_boundary=carbon_boundary, **common)
    try:
        if ph_mode == 'calculated':
            state = calculate_equilibrium_ph(
                totals_molal,
                carbon_boundary='closed',
                phases=phases,
                residual_charge=residual_charge_eq_per_kgw,
            )
        else:
            state = solve(totals_molal, ph, phases=phases)
    except DeliveryError as error:
        if error.code != 'activity_model_out_of_range':
            raise
        return _not_supported_unsolved(
            'ionic_strength_outside_domain', ph=ph, carbon_boundary=carbon_boundary, **common
        )
    return _ec_from_state(state, **common)


_ASSAY_CHARGES = {
    'Ca+2': 2,
    'Mg+2': 2,
    'Fe+2': 2,
    'Mn+2': 2,
    'Zn+2': 2,
    'Cu+2': 2,
    'Fe+3': 3,
    'K+': 1,
    'Na+': 1,
    'NH4+': 1,
    'NO3-': -1,
    'Cl-': -1,
    'SO4-2': -2,
    'MoO4-2': -2,
    'CO3-2': -2,
    'Edta-4': -4,
    'Edd-4': -4,
    'Dtp-5': -5,
    'Citrate-3': -3,
    'H3BO3': 0,
    'Ure': 0,
}
_PHOSPHATE_FORM_CHARGES = {'H2PO4-': -1, 'HPO4-2': -2, 'H3PO4': 0}


@dataclass(frozen=True)
class DeclaredPureWater:
    """EXPERIMENTAL: declared ion-free water (RO or distilled) with an
    id.
    """

    water_id: str
    kind: str = 'RO'

    def __post_init__(self):
        if not isinstance(self.water_id, str) or not self.water_id.strip():
            raise DeliveryError('missing_field', 'DeclaredPureWater needs a nonempty water_id')
        if self.kind not in ('RO', 'distilled'):
            raise DeliveryError(
                'invalid_value', "DeclaredPureWater kind must be 'RO' or 'distilled'"
            )


def _validate_doses(doses):
    if not isinstance(doses, Mapping):
        raise DeliveryError(
            'invalid_value', 'doses must be a mapping of product name to g/kg water'
        )
    for name, dose in doses.items():
        if not _is_number(dose) or dose < 0:
            raise DeliveryError('invalid_value', f'dose for {name!r} must be a finite number >= 0')


def assay_charge_residual(doses_g_per_kg_water: Mapping[str, float], *, materials=None) -> dict:
    """EXPERIMENTAL: declared-form charge residual of catalogue doses.

    Returns {'eq_per_kgw', 'percent'}; percent = 100 * sum(z m) / sum(|z| m),
    pH-independent, computed from each product's declared ion forms.
    Products in ``materials`` (resolved user grades or lots) use their
    own assays, so the O5 gate tests the analysis actually dosed.
    """
    _validate_doses(doses_g_per_kg_water)
    net = absolute = 0.0
    for name, product_chemistry, totals in catalogue_dose_contributions(
        doses_g_per_kg_water, materials=materials
    ):
        components = product_chemistry.components
        phosphate_z = next(
            (z for form, z in _PHOSPHATE_FORM_CHARGES.items() if form in components), None
        )
        # Borax (Na2B4O7 -> 2 Na+ + 2 B(OH)4- + 2 B(OH)3) declares -0.5
        # per B; equilibrium totals keep the neutral H3BO3 basis and pH
        # forms borate.
        boron_z = -0.5 if ('B(OH)4-' in components or 'borax' in components) else 0
        for basis, amount in totals.items():
            if basis == 'PO4-3':
                if phosphate_z is None:
                    raise DeliveryError(
                        'unsupported_product_chemistry',
                        f'{name!r} has phosphate but no declared phosphate form',
                    )
                z = phosphate_z
            elif basis == 'H3BO3':
                z = boron_z
            elif basis in _ASSAY_CHARGES:
                z = _ASSAY_CHARGES[basis]
            else:
                raise DeliveryError(
                    'unsupported_product_chemistry', f'no assay charge for {basis!r}'
                )
            net += z * amount
            absolute += abs(z) * amount
    return {'eq_per_kgw': net, 'percent': 100 * net / absolute if absolute > 0 else 0.0}


def _materials_audit(doses: Mapping[str, float], materials) -> dict:
    """Provenance with per-nutrient basis for every dosed product
    (shipped unless in materials).
    """
    chosen = dict(materials or {})
    return {
        name: material_audit_entry(chosen.get(name) or resolve_material(name)) for name in doses
    }


def calculate_irrigation_ec(
    doses_g_per_kg_water: Mapping[str, float],
    *,
    recipe_id: str,
    water: BalancedWaterAnalysis | DeclaredPureWater,
    water_analysis_id: str | None = None,
    reagent_additions_molal: Mapping[str, float] | None = None,
    reagent_id: str | None = None,
    ph_mode: str,
    ph: float | None = None,
    phase_policy: str,
    phases: Sequence[str] = (),
    carbon_boundary: str = 'closed',
    temperature_c: float = 25.0,
    materials: Mapping | None = None,
) -> IrrigationECResult:
    """EXPERIMENTAL: irrigation EC25 of a catalogue recipe in stated
    water.

    Water is a BalancedWaterAnalysis (with water_analysis_id) or a
    DeclaredPureWater. Reagent additions are acid-base-neutral totals
    (protons implicit) and are excluded from the assay residual.
    ``materials`` optionally maps dosed product names to
    ResolvedMaterial (user grade or lot); the audit records every dosed
    product's provenance under 'materials'. A blend of undisclosed
    composition gives not_supported / composition_undisclosed. Accuracy
    on fertilizer mixtures has not been established.
    """
    _require_id(recipe_id, 'recipe_id')
    if isinstance(water, BalancedWaterAnalysis):
        if not isinstance(water_analysis_id, str) or not water_analysis_id.strip():
            raise DeliveryError(
                'incomplete_water_analysis',
                'water_analysis_id is required with a BalancedWaterAnalysis',
            )
        totals = dict(water.totals)
        water_kind, water_id = 'balanced_analysis', water_analysis_id
    elif isinstance(water, DeclaredPureWater):
        if water_analysis_id is not None:
            raise DeliveryError(
                'incomplete_water_analysis', 'DeclaredPureWater takes no water_analysis_id'
            )
        totals = {}
        water_kind, water_id = f'declared_pure:{water.kind}', water.water_id
    else:
        raise DeliveryError(
            'incomplete_water_analysis', 'supply a balanced complete analysis or DeclaredPureWater'
        )
    _validate_doses(doses_g_per_kg_water)
    if reagent_additions_molal is not None and not isinstance(reagent_additions_molal, Mapping):
        raise DeliveryError(
            'invalid_value',
            'reagent_additions_molal must be a mapping of base name to mol/kg water',
        )
    additions = dict(reagent_additions_molal or {})
    if bool(additions) != (reagent_id is not None):
        raise DeliveryError(
            'missing_field', 'reagent_id is required if and only if reagent additions are given'
        )
    if additions:
        _require_id(reagent_id, 'reagent_id')
    bases = set(chemistry()['bases'])
    for name, amount in additions.items():
        if name not in bases or not _is_number(amount) or amount < 0:
            raise DeliveryError(
                'invalid_value',
                f'reagent addition {name!r} must be a catalogue base with a finite amount >= 0',
            )
    audit_inputs = {
        'recipe_id': recipe_id,
        'water_kind': water_kind,
        'water_id': water_id,
        'reagent_id': reagent_id,
        'reagent_additions_molal': dict(additions),
        'doses_g_per_kg_water': dict(doses_g_per_kg_water),
        'catalogueSha256': hashlib.sha256(read_bytes('data/library.json')).hexdigest(),
        'identitiesSha256': IDENTITIES_SHA256,
    }
    try:
        dose_totals = catalogue_dose_totals(doses_g_per_kg_water, materials=materials)
        residual = assay_charge_residual(doses_g_per_kg_water, materials=materials)
    except DeliveryError as error:
        if error.code != 'composition_undisclosed':
            raise
        # Mode inputs are still validated; then the whole chemistry
        # result is refused.
        phases, _ = _validate_request(
            ph_mode=ph_mode,
            ph=ph,
            phase_policy=phase_policy,
            phases=phases,
            temperature_c=temperature_c,
            carbon_boundary=carbon_boundary,
            assay_residual_eq=0.0,
        )
        audit_inputs.update(
            materials=_materials_audit(doses_g_per_kg_water, materials),
            assay_charge_residual_declared_percent=None,
            solution_id=recipe_id,
        )
        return _not_supported_unsolved(
            'composition_undisclosed',
            ph_mode=ph_mode,
            ph=ph,
            phase_policy=phase_policy,
            phases=phases,
            carbon_boundary=carbon_boundary,
            assay_residual_eq=None,
            assay_residual_percent=None,
            audit_inputs=audit_inputs,
        )
    for basis, amount in dose_totals.items():
        totals[basis] = totals.get(basis, 0.0) + amount
    for basis, amount in additions.items():
        totals[basis] = totals.get(basis, 0.0) + amount
    audit_inputs.update(
        materials=_materials_audit(doses_g_per_kg_water, materials),
        assay_charge_residual_declared_percent=residual['percent'],
    )
    return calculate_ec_from_totals(
        totals,
        solution_id=recipe_id,
        ph_mode=ph_mode,
        ph=ph,
        phase_policy=phase_policy,
        phases=phases,
        carbon_boundary=carbon_boundary,
        temperature_c=temperature_c,
        assay_charge_residual_eq_per_kgw=residual['eq_per_kgw'],
        assay_charge_residual_percent=residual['percent'],
        audit_inputs=audit_inputs,
    )


BAND_END_NOTE = (
    'Band ends are corner cases (every product at its minimum, or every product '
    'at its maximum), not statistical bounds.'
)


def _end_material(material, end: str):
    """Copy of a resolved material whose record elements are its band
    end, or None if any end is open.
    """
    edge = material.band_minimum if end == 'minimum' else material.band_maximum
    elements = {}
    for key in material.record['elements']:
        if edge.get(key) is None:
            return None
        elements[key] = edge[key]
    return replace(material, record={**material.record, 'elements': elements})


def calculate_irrigation_ec_band(
    doses_g_per_kg_water: Mapping[str, float],
    *,
    materials: Mapping | None = None,
    joint_scenarios: Mapping | None = None,
    **kwargs,
) -> dict:
    """EXPERIMENTAL: irrigation EC25 chemistry at nominal and nutrient
    band ends.

    Takes the arguments of calculate_irrigation_ec. Returns ``nominal``,
    ``minimum`` and ``maximum`` (each an IrrigationECResult with its own
    pH, warnings and EC) and a ``note``. The minimum end sets every
    dosed product to its band minimum and the maximum end to its band
    maximum: corner cases, not statistical bounds. An end where any
    dosed product has an open band end (a shipped product has none) is
    not_supported / band_end_open; nothing is substituted. Each end's
    audit records ``band_end``; ``audit['materials']`` carries the
    nominal provenance. An open end reports no nominal numbers (its
    audit assay residual is None too). Optional joint_scenarios maps
    named scenarios to complete material mappings for all dosed
    products. Each mapping describes a coherent joint assay realization;
    no independence, probability or statistical bounds are inferred.
    Results in scenarios retain individual domain/coverage failures,
    never an envelope promise.
    """
    if joint_scenarios is not None:
        if not isinstance(joint_scenarios, Mapping) or any(
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(scenario, Mapping)
            or set(scenario) != set(doses_g_per_kg_water)
            or any(not isinstance(material, ResolvedMaterial) for material in scenario.values())
            for name, scenario in joint_scenarios.items()
        ):
            raise DeliveryError(
                'invalid_ec_scenarios', 'named scenarios must cover all dosed products'
            )
    nominal = calculate_irrigation_ec(doses_g_per_kg_water, materials=materials, **kwargs)
    chosen = dict(materials or {})
    sources = {name: chosen.get(name) or resolve_material(name) for name in doses_g_per_kg_water}
    result = {'nominal': nominal}
    for end in ('minimum', 'maximum'):
        built = {name: _end_material(material, end) for name, material in sources.items()}
        if any(material is None for material in built.values()):
            # The nominal call above already validated every input (mode
            # and phase errors raise).
            result[end] = replace(
                nominal,
                status='not_supported',
                reason='band_end_open',
                ec25_ms_cm=None,
                known_species_subtotal_ms_cm=None,
                contributions_ms_cm={},
                transport_numbers={},
                missing_species=(),
                unrecorded_counterions_eq_per_kgw=None,
                assay_charge_residual={'eq_per_kgw': None, 'percent': None},
                ph=None,
                ionic_strength=None,
                precipitated_molal={},
                warnings=(),
                bounded=False,
                ec25_range_ms_cm=None,
                uncertainty_ms_cm=None,
                uncovered_bound_ms_cm=None,
                audit={
                    **{k: v for k, v in nominal.audit.items() if k != 'phosphate_interpolation'},
                    'band_end': end,
                    'ph': None,
                    'solver_iterations': None,
                    'charge_balance': None,
                    'uncovered_bound_ms_cm': None,
                    'supplementaryCoefficients': False,
                    'phosphate_fit_max_ionic_strength': None,
                    'assay_charge_residual_declared_percent': None,
                },
            )
            continue
        ended = calculate_irrigation_ec(doses_g_per_kg_water, materials=built, **kwargs)
        result[end] = replace(ended, audit={**ended.audit, 'band_end': end})
    if joint_scenarios is not None:
        result['scenarios'] = {}
        for name, scenario in joint_scenarios.items():
            calculated = calculate_irrigation_ec(
                doses_g_per_kg_water, materials=scenario, **kwargs
            )
            components = copy.deepcopy(calculated.uncertainty_components)
            components['input'] = {
                'status': 'joint_scenario_only',
                'scenario': name,
                'bound_ms_cm': None,
            }
            result['scenarios'][name] = replace(
                calculated,
                uncertainty_components=components,
                audit={**calculated.audit, 'input_scenario': name},
            )
    result['note'] = BAND_END_NOTE
    return result


def calculate_irrigation_ec_from_plan(
    plan: EquilibriumPhPlan, *, phase_policy: str = 'dissolved'
) -> IrrigationECResult:
    """EXPERIMENTAL: irrigation EC25 on an EquilibriumPhPlan's own
    target state.

    The plan's solved target state is used as supplied at plan.target_ph
    and is never re-solved; carbon boundary is closed. A plan that
    carries phases needs phase_policy='equilibrated'. Accuracy on
    fertilizer mixtures has not been established.
    """
    plan_audit = plan.audit
    doses = dict(plan_audit['productDosesGPerKgWater'])
    recipe_id = (
        'plan-recipe:'
        + hashlib.sha256(
            json.dumps(
                {
                    'productDosesGPerKgWater': plan_audit['productDosesGPerKgWater'],
                    'finalVolumeLitres': plan_audit['finalVolumeLitres'],
                },
                sort_keys=True,
            ).encode('utf-8')
        ).hexdigest()
    )
    residual = assay_charge_residual(doses)
    phases, reason = _validate_request(
        ph_mode='supplied',
        ph=plan.target_ph,
        phase_policy=phase_policy,
        phases=tuple(plan_audit['phases']),
        temperature_c=plan_audit['temperatureC'],
        carbon_boundary='closed',
        assay_residual_eq=residual['eq_per_kgw'],
        assay_residual_percent=residual['percent'],
    )
    audit_inputs = {
        'solution_id': recipe_id,
        'recipe_id': recipe_id,
        'water_kind': 'plan_water_totals',
        'water_id': plan.water_analysis_id,
        'reagent_id': plan.reagent_id,
        'reagent_molal': plan.equilibrium.nitric_acid_molal,
        'doses_g_per_kg_water': doses,
        'catalogueSha256': plan_audit['catalogueSha256'],
        'waterTotalsMolal': dict(plan_audit['waterTotalsMolal']),
        'initialPh': plan_audit['initialPh'],
        'assay_charge_residual_declared_percent': residual['percent'],
        # The plan's own material provenance, copied so the EC audit
        # stands on its own.
        'materials': copy.deepcopy(plan_audit['materials']),
        'identitiesSha256': plan_audit['identitiesSha256'],
    }
    common = dict(
        ph_mode='supplied',
        phase_policy=phase_policy,
        phases=phases,
        assay_residual_eq=residual['eq_per_kgw'],
        assay_residual_percent=residual['percent'],
        audit_inputs=audit_inputs,
    )
    if reason is not None:
        return _not_supported_unsolved(
            reason, ph=plan.target_ph, carbon_boundary='closed', **common
        )
    return _ec_from_state(plan.equilibrium.target, **common)


def compare_measured_ec(
    prediction: IrrigationECResult,
    *,
    measured_ec25_ms_cm: float,
    meter_reference_temperature_c: float,
) -> dict:
    """EXPERIMENTAL post-mix comparison: the difference or range
    membership, no verdict or tolerance.

    An 'estimated' prediction gives the difference from its single value;
    ``ec25_range_ms_cm`` and ``within_range`` are None. A 'range'
    prediction has no single value, so the predicted value and both
    differences are None; ``ec25_range_ms_cm`` is its range and
    ``within_range`` is True when the measurement lies inside it (both
    ends inclusive). Neither is a pass/fail. A 'not_supported'
    prediction raises incomplete_prediction.
    """
    if not isinstance(prediction, IrrigationECResult):
        raise DeliveryError('invalid_value', 'prediction must be an IrrigationECResult')
    if prediction.status not in ('estimated', 'range'):
        raise DeliveryError(
            'incomplete_prediction', 'only an estimated or range prediction can be compared'
        )
    if not _is_number(meter_reference_temperature_c) or meter_reference_temperature_c != 25:
        raise DeliveryError(
            'temperature_reference_mismatch', 'meter reference temperature must be 25 C'
        )
    if not _is_number(measured_ec25_ms_cm) or measured_ec25_ms_cm < 0:
        raise DeliveryError(
            'invalid_value', 'measured_ec25_ms_cm must be a finite non-negative number'
        )
    predicted = prediction.ec25_ms_cm  # None for a range: there is no midpoint
    difference = None if predicted is None else measured_ec25_ms_cm - predicted
    ec_range = prediction.ec25_range_ms_cm if prediction.bounded else None
    within = None if ec_range is None else ec_range[0] <= measured_ec25_ms_cm <= ec_range[1]
    return {
        'predicted_ec25_ms_cm': predicted,
        'measured_ec25_ms_cm': measured_ec25_ms_cm,
        'difference_ms_cm': difference,
        'relative_difference_percent': 100 * difference / predicted if predicted else None,
        'audit': dict(prediction.audit),
        'qualifier': prediction.qualifier,
        'ec25_range_ms_cm': ec_range,
        'within_range': within,
    }
