# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared inputs, recipe reconstruction and assessment for pH
candidates. Both sequential and joint fitting use the same checks.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from .aqueous_model import AqueousResult
from .composition import ATOMIC, assay_drift, formula_mass
from .delivery_contracts import DeliveryError
from .engine import (
    PH_REAGENT,
    charge_report,
    counterion_note,
    diagnose,
    forward,
    recipe_report,
    score,
)
from .inputs import finite
from .nitrogen import fitted_targets, total_n_report
from .nutrient_acceptance import assess_incidental, assessed_limits, name_sources
from .product_conversion import counterion_sodium_mg_per_l, material_inventory
from .requirement_fit import met
from .saturation_policy import assess_saturation

_K, _C, _O, _H = ATOMIC['K'], ATOMIC['C'], ATOMIC['O'], ATOMIC['H']

# formula -> (direction, basis moles added per mole of reagent, g/mol,
# nutrient g per mole of reagent)
REAGENTS = {
    'HNO3': ('acid', {'NO3-': 1}, formula_mass('HNO3'), {'N_NO3': ATOMIC['N']}),
    'H3PO4': ('acid', {'PO4-3': 1}, formula_mass('H3PO4'), {'P': ATOMIC['P']}),
    'H2SO4': ('acid', {'SO4-2': 1}, formula_mass('H2SO4'), {'S': ATOMIC['S']}),
    'C6H8O7': ('acid', {'Citrate-3': 1}, formula_mass('C6H8O7'), {}),
    'KOH': ('base', {'K+': 1}, _K + _O + _H, {'K': _K}),
    'KHCO3': ('base', {'K+': 1, 'CO3-2': 1}, _K + _H + _C + 3 * _O, {'K': _K}),
    'K2CO3': ('base', {'K+': 2, 'CO3-2': 1}, 2 * _K + _C + 3 * _O, {'K': 2 * _K}),
}


@dataclass(frozen=True)
class PhCandidate:
    """One pH reagent tried in one direction: its dose, reagent amount,
    nutrient contribution and solved solutions, or why it was not
    usable.
    """

    product_id: str
    formula: str
    direction: str
    status: str
    dose_molal: float | None = None
    reagent_mass_g: float | None = None
    reagent_volume_litres: float | None = None
    nutrient_contribution: dict | None = None
    recommendation: dict | None = None
    mixed: AqueousResult | None = None
    target: AqueousResult | None = None
    iterations: int = 0
    loss: float | None = None
    error_code: str | None = None
    message: str | None = None
    product_record: dict | None = None
    saturation: dict | None = None
    joint_result: dict | None = None


def _positive(value, name):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not finite(value)
        or value <= 0
    ):
        raise DeliveryError('invalid_value', f'{name} must be finite and positive')
    return float(value)


def _check_product(product):
    if not isinstance(product, Mapping):
        raise DeliveryError('invalid_type', 'reagent products must be mappings')
    for key in ('id', 'source', 'revision', 'recordedAt'):
        if not isinstance(product.get(key), str) or not product[key].strip():
            raise DeliveryError('missing_field', f'reagent product {key} is required')
    if product.get('chemicalFormula') not in REAGENTS:
        raise DeliveryError('unsupported_reagent', 'supported identities: ' + ', '.join(REAGENTS))
    fraction = _positive(product.get('massFraction'), 'massFraction')
    if fraction > 1:
        raise DeliveryError('inconsistent_assay', 'massFraction cannot exceed one')
    density = product.get('densityKgPerL')
    if density is not None:
        density = _positive(density, 'densityKgPerL')
    return fraction, density


def nutrient_salts(salts):
    """Products the coupled plan offers to the nutrient fit: no pH
    reagents and no acids (#76).
    """
    acids = {formula for formula, (direction, *_rest) in REAGENTS.items() if direction == 'acid'}
    return [
        s
        for s in salts
        if s.get('role') != PH_REAGENT and str(s.get('formula') or '') not in acids
    ]


def make_joint_problem(salts, reagent, targets, water, *, reagent_solvent_fraction, **conditions):
    """Compile a fixed-target contract from supplied nutrient and
    reagent records.

    conditions supplies the explicit water components, final solvent
    mass/volume, target pH, reference charge and reagent mass cap
    required by JointProblem. Reagent solvent fraction is declared
    separately; assay remainder is not water. This compiler does not run
    the sequential or joint optimizer. Fertilizer carrier or hydrate
    solvent is not inferred; use explicit JointSource records when
    needed.
    """
    from .inputs import number
    from .joint_problem import JointSource, JointProblem

    reagent_solvent_fraction = number(reagent_solvent_fraction, "reagent solvent fraction")
    if len(nutrient_salts(salts)) != len(salts):
        raise DeliveryError('invalid_role', 'pH reagents cannot also be fertilizer variables')
    fraction, density = _check_product(reagent)
    _, components, molar_mass, nutrients = REAGENTS[reagent['chemicalFormula']]
    if reagent_solvent_fraction + fraction > 1:
        raise DeliveryError('inconsistent_assay', 'active and solvent fractions exceed one')
    sources = []
    for salt in salts:
        inventory = material_inventory(salt)
        sources.append(
            JointSource(
                salt['id'],
                {k: v / 100 for k, v in inventory['nutrient_percent'].items()},
                inventory['components_moles_per_gram'],
            )
        )
    active = JointSource(
        reagent['id'],
        {k: fraction * g / molar_mass for k, g in nutrients.items()},
        {k: fraction * n / molar_mass for k, n in components.items()},
        solvent_fraction=reagent_solvent_fraction,
        density_kg_per_litre=density,
    )
    if isinstance(targets, Mapping):
        targets = fitted_targets(targets)  # nitrogen rows as recommend fits them (D1, G24)
    return JointProblem(tuple(sources), active, targets, water, **conditions)


def judge_candidate(
    recommendation, target, maximum_concentrations, over_dose=False, accepted='accepted'
):
    """Final acceptance of one candidate: dose, then hard limits. A
    precipitation risk is returned with the candidate and never
    rejects it (decision G12).
    """
    incidental = assess_incidental(
        recommendation['rows'], assessed_limits(maximum_concentrations, recommendation)
    )
    saturation = assess_saturation(target)
    if over_dose:
        return (
            'rejected',
            'dose_limit_exceeded',
            'dose exceeds the reagent volume limit or solvent inventory',
            saturation,
        )
    if incidental['limitViolations']:
        return (
            'rejected',
            'nutrient_limit_exceeded',
            'the plan exceeds an explicit nutrient maximum',
            saturation,
        )
    if incidental['requiresReview']:
        return (
            'requires_review',
            None,
            'incidental nutrient contributions need review',
            saturation,
        )
    return accepted, None, None, saturation


def blend_recipe(pool, targets, supply, endpoints, weight, maxima):
    """Conserve product doses and rebuild assessments for a convex
    recipe blend.

    Incidental nutrients are assessed against the same limits as the
    endpoint recipes, including the ammonium allowance they report
    (G23), and total N is recomputed from the rebuilt rows (water,
    products and the reagent's supply).
    """
    maxima = assessed_limits(maxima, endpoints[0])
    entries = {s['id']: s for r in endpoints for s in r['salts']}
    doses = {}
    for recipe, factor in zip(endpoints, (1 - weight, weight)):
        for salt in recipe['salts']:
            doses[salt['id']] = doses.get(salt['id'], 0.0) + factor * salt['gramsPerLitre']
    salts = [dict(entries[key], gramsPerLitre=g) for key, g in doses.items() if g > 0]
    result = _assess_recipe(pool, targets, supply, endpoints[0], salts, maxima)
    if 'substitutionSearch' in result:
        result['substitutionSearch'] = dict(
            result['substitutionSearch'],
            method='convex blend of searched endpoint recipes; no global search certificate',
            attemptedProductIds=[
                [salt['id'] for salt in endpoint['salts']] for endpoint in endpoints
            ],
        )
    return result


def _product_notes(warnings, products, doses):
    """The warnings with the product notes rewritten for the products and
    doses of this recipe (#521): assay drift and counterion sodium are
    written again, and an "is included" note stays only for a product that
    is still dosed. Every other warning is kept as it was.
    """
    names = {p['name'] for p in products}
    kept = [
        w
        for w in warnings
        if not w.startswith('Fit includes formula counterion')
        and ' was dosed from its stored assay: ' not in w
        and (' is included' not in w or w.split(' is included', 1)[0] in names)
    ]
    kept.extend(note for note in map(assay_drift, products) if note)
    sodium = counterion_sodium_mg_per_l([(p, doses[p['id']]) for p in products])
    if sodium > 0:
        kept.append(counterion_note(sodium))
    return kept


def _assess_recipe(pool, targets, supply, recipe, salts, maxima):
    """Reassess fixed product doses and actual supply without rerunning
    the fit.
    """
    maxima = assessed_limits(maxima, recipe)
    by_id = {p['id']: p for p in pool}
    doses = {s['id']: s['gramsPerLitre'] for s in salts}
    grams = [doses.get(p['id'], 0.0) for p in pool]
    loss, rows = score(forward(pool, grams, supply), targets)
    result = dict(
        recipe,
        salts=salts,
        saltIds=[s['id'] for s in salts],
        grams=grams,
        rows=rows,
        loss=loss,
    )
    warnings = _product_notes(result['warnings'], [by_id[s['id']] for s in salts], doses)
    result.update(recipe_report(rows, grams, warnings, maxima))
    result['totalN'] = total_n_report(rows, targets)
    name_sources(result, salts, pool, supply)
    result['unmetTargets'] = diagnose(
        pool,
        targets,
        supply,
        rows,
        maxima,
        frozenset(s for s, v in maxima.items() if v > 0),
        False,
    )
    result['materialInventory'] = [
        dict(
            recordId=s['id'],
            name=s['name'],
            gramsPerLitre=s['gramsPerLitre'],
            **material_inventory(by_id[s['id']]),
        )
        for s in salts
    ]
    charge_report(result)
    selected = {s['id'] for s in salts}
    result['excluded'] = [e for e in result['excluded'] if e.get('id') not in selected]
    result['requirementConflicts'] = [
        dict(symbol=s, reason='target_above_maximum', targetPpm=t, maximumPpm=maxima[s])
        for s, t in targets.items()
        if s in maxima and t > maxima[s]
    ] + [
        dict(symbol=s, reason='water_above_maximum', waterPpm=supply[s], maximumPpm=limit)
        for s, limit in (maxima | {s: 0 for s, t in targets.items() if t == 0}).items()
        if (not met(0.0, supply.get(s, 0)) if targets.get(s) == 0 else supply.get(s, 0) > limit)
    ]
    if result['requirementConflicts']:
        result['feasible'] = False
    if 'substitutionSearch' in result:
        result['substitutionSearch'] = dict(
            result['substitutionSearch'],
            status='candidate_found' if result['feasible'] else 'search_incomplete',
        )
    return result
