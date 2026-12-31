# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Explicit, inspectable water-to-recipe-to-chemistry planning
orchestration.
"""

from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal
import math
from collections.abc import Mapping

from .calculated_ph import calculate_equilibrium_ph
from .canonical_result import CanonicalResult
from .composition import InputError, product_name_collision, validate_profile, validate_targets
from .delivery_contracts import DeliveryError
from .progress import report
from .delivery_quantities import SolventBasis, VolumeLitres, final_solution_recipe
from .engine import recommend, gap_for, load_library
from .inputs import finite
from .measured_water import (
    BalancedWaterAnalysis,
    balance_water_analysis,
    nutrient_mg_per_litre,
)
from .equilibrium_delivery import plan_equilibrium_delivery
from .ph_planning import plan_ph
from .product_conversion import catalogue_dose_totals
from .material_chemistry import material_chemistry
from .materials import make_grade, resolve_material
from .stock_planning import plan_stocks
from .acid_selection import plan_acid_options
from .deviation_ranges import normalize_ranges
from .evaluated_remedies import evaluate_remedies
from .ph_adjustment import normalize_target_ph, plan_coupled_ph
from .requirement_fit import PH_TOLERANCE, declared_error_percent, met, reagent_shift_exceeds
from .nutrient_acceptance import (
    assess_incidental,
    review_rows,
    assess_water_basis,
    assessed_limits,
    name_sources,
)


# Chemistry a later stage may build on: calculated, or calculated with a
# point for review.
USABLE = ('calculated', 'requires_review')
# Every status a workflow stage can have: calculated, calculated with a point for
# review, waiting for an input, stopped by an error or a limit, or outside the
# model's range (not calculated).
STAGE_STATUSES = ('calculated', 'requires_review', 'needs_input', 'blocked', 'not_calculated')


@dataclass
class WorkflowStage:
    """One workflow stage: its status, value, the inputs it still needs,
    or the error code and message that stopped it.
    """

    status: str
    value: object = None
    required_inputs: tuple = ()
    error_code: str | None = None
    message: str | None = None

    def __post_init__(self):
        if self.status not in STAGE_STATUSES:
            raise DeliveryError(
                'invalid_value',
                f'stage status must be one of {STAGE_STATUSES}, got {self.status!r}',
            )


@dataclass
class FertilizerWorkflow:
    """The recommendation, water, nutrient gap and pH target, with each
    stage's result; the pH must still be measured after mixing.
    """

    recommendation: dict
    water: dict
    nutrient_gap: dict
    target_ph: float
    stages: dict = field(default_factory=dict)
    post_mix_measurement_required: bool = True
    maximum_concentrations: dict | None = None
    # Laboratory and charge-balanced water at the final volume, and the
    # limits whose decision the balancing alone would change (#84). None
    # when the water was not charge-balanced.
    water_basis: dict | None = None
    canonical_result: CanonicalResult | None = None
    remedies: dict = field(default_factory=dict)
    # The acceptable pH interval (low, high) when one was given instead of a point
    # (contract Q31); target_ph is then None until the pH stage names the bound it aims at.
    ph_interval: tuple | None = None
    # The user's acceptable deviation ranges (contract Q26); None when none were given.
    deviation_ranges: dict | None = None


# Stages that plan a reagent to one pH point. They do not pick a point from an interval.
POINT_PH_STAGES = ('nitric', 'titration', 'acid_selection')
# What a progress line says while each stage runs (#525).
STAGE_PROGRESS = {
    'chemistry': 'checking the chemistry of the mix',
    'titration': 'planning the acid',
    'acid_selection': 'choosing the acid',
    'ph_adjustment': 'fitting the recipe and pH together',
    'volumetric_stocks': 'sizing the stock solutions',
}


def _positive(value, name):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not finite(value)
        or value <= 0
    ):
        raise DeliveryError('invalid_value', f'{name} must be finite and positive')
    return float(value)


def _graded(supplied, library):
    """Catalogue record and resolved material of a product carrying a
    supplier label grade.

    The record keeps the catalogue name and formula, takes the resolved
    label assay as its elements and is identified by the catalogue id or
    the resolved id (<catalogue id>+<grade id>). A compound declared
    from its data sheet (composition ``declared_ions``) is its own
    record, identified by its grade id, which must not be a catalogue
    id.
    """
    name = supplied.get('name')
    if (
        isinstance(supplied['grade'], Mapping)
        and supplied['grade'].get('composition') == 'declared_ions'
    ):
        resolved = resolve_material(name, grade=make_grade(supplied['grade']))
        if (
            supplied.get('id') != resolved.record['id']
            or supplied['id'] in library
            or supplied.get('elements') != resolved.record['elements']
        ):
            raise DeliveryError(
                'product_chemistry_mismatch',
                f'{name}: a declared compound is identified by its '
                'grade id and takes the label assay',
            )
        return dict(supplied), resolved
    reference = next((p for p in library.values() if p['name'] == name), None)
    if reference is None:
        raise DeliveryError(
            'product_chemistry_mismatch', f'graded product {name!r} is not a catalogue product'
        )
    # A label off its compound is reconciled in the chemistry, never
    # refused (decision G5).
    resolved = resolve_material(name, grade=make_grade(supplied['grade']))
    if (
        supplied.get('id') not in (reference['id'], resolved.record['id'])
        or supplied.get('formula') != reference.get('formula')
        or supplied.get('elements') != resolved.record['elements']
    ):
        raise DeliveryError(
            'product_chemistry_mismatch',
            f'{name}: a graded product keeps its catalogue identity and takes the label assay',
        )
    return reference, resolved


def _dose_totals(doses, materials, products):
    """Dose totals of the supplied records; graded products convert
    through their resolved material.
    """
    return catalogue_dose_totals(
        doses, materials={n: m for n, m in materials.items() if n in doses}, products=products
    )


def _mix_inputs(totals, *, residual_charge, temperature_c, carbon_boundary, phases):
    """Snapshot the exact ordered inventory and calculated-pH inputs."""
    return tuple(totals.items()), residual_charge, temperature_c, carbon_boundary, tuple(phases)


def _ph_arguments(config):
    """The calculated-pH arguments of an equilibrium configuration:
    closed carbon is the stated model condition, never a declaration
    (decision G1).
    """
    return {
        'carbon_boundary': config.get('carbon_boundary', 'closed'),
        'temperature_c': config['temperature_c'],
        'phases': config['phases'],
    }


# A dosed product whose declared ions cannot be modelled: nutrients
# stand, no pH is planned.
NOT_MODELLABLE = 'ph_not_planned_for_product'
# The pH stage names what it needs or what the model cannot reach; the
# recipe stands (G2, G3).
ALKALINITY_NEEDED = 'measure alkalinity (HCO3) of the water'
OUT_OF_RANGE = "ionic strength above 0.1 mol/kg: outside the activity model's range"
OUT_OF_RANGE_CODE = 'activity_model_out_of_range'
PH_NOT_PLANNED = (NOT_MODELLABLE, 'missing_carbon', OUT_OF_RANGE_CODE)


def _not_planned(stage):
    """A stage stopped by a product that cannot be modelled needs input;
    it is not a block.
    """
    if stage.error_code == NOT_MODELLABLE:
        stage.status = 'needs_input'


def unreviewed_reason(recommendation, water=None, amounts=None):
    """Why a feasible formulation needs review: incidental nutrients
    with no declared maximum, for the part the products add (``water`` is
    the analysed water's mg/L at the final volume; ``amounts`` the stated
    amounts that need no maximum).
    """
    found = [
        f'{row["symbol"]} {row["ppm"]:.3g} mg/L'
        for row in review_rows(recommendation['incidentalContributions'], water, amounts)
    ]
    return (
        (
            'incidental nutrients with no declared maximum: '
            + ', '.join(found)
            + '; check them, or declare maximum concentrations'
        )
        if found
        else None
    )


def blocks(recommendation):
    """True when a recipe cannot be used at all: it breaks a declared
    maximum. A missed target is not a block; it is a reported
    deviation (G25).
    """
    return bool(recommendation['limitViolations'])


def signed_percent(value):
    """A signed percentage to three significant figures in fixed
    notation: +1400, -0.323.
    """
    return format(Decimal(f'{value:.3g}'), '+f')


def _miss(row):
    """One missed target in plain words; a declared zero has no relative
    difference.
    """
    if row['deltaPct'] is None:
        return f'{row["symbol"]} {row["final"]:.3g} mg/L for a declared 0'
    return f'{row["symbol"]} {signed_percent(row["deltaPct"])} %'


def missed_message(recommendation):
    """The targets a recipe misses beyond the numerical tolerance, in
    plain words, or None.
    """
    missed = [
        _miss(r)
        for r in recommendation['rows']
        if r['target'] and r['deltaPct'] is not None and not met(r['target'], r['final'])
    ]
    return ('targets missed: ' + ', '.join(missed)) if missed else None


def limit_message(recommendation):
    """Why a recipe is not feasible, in plain words: a declared maximum
    it breaks, else the targets it misses beyond the numerical
    tolerance.
    """
    broken = [
        f'{v["symbol"]} would be {v["ppm"]:.3g} mg/L, above the declared maximum '
        f'{v["maximumPpm"]:.3g} mg/L'
        for v in recommendation['limitViolations']
    ]
    if broken:
        return '; '.join(broken)
    return missed_message(recommendation) or 'no recipe meets the targets'


def no_reagent_message(plan):
    """Why no pH reagent was selected: none offered in the needed
    direction, or the reasons each one failed.
    """
    if any(c.joint_result is not None for c in plan.candidates):
        return 'no offered candidate has passed joint workflow acceptance: ' + '; '.join(
            f'{(c.product_record or {}).get("name") or c.product_id}: '
            f'{c.message or (c.joint_result or {}).get("reason") or c.error_code or c.status}'
            for c in plan.candidates
        )
    if plan.direction == 'none':
        # Issue #212: a feed already at its target pH needs no reagent.
        text = (
            f'the feed mixes at pH {plan.unadjusted_ph:.2f}, within {PH_TOLERANCE:g} of the '
            f'target pH {plan.target_ph:.2f}: no pH reagent is needed'
        )
        rejected = [c for c in plan.candidates if c.status == 'rejected']
        if rejected:
            text += '; the plan without a reagent is not acceptable: ' + '; '.join(
                f'{(c.product_record or {}).get("name") or c.product_id}: '
                f'{c.message or c.error_code or c.status}'
                for c in rejected
            )
        return text
    need = 'an acid' if plan.direction == 'acid' else 'a base'
    tried = [
        c
        for c in plan.candidates
        if c.direction == plan.direction and c.status != 'not_applicable'
    ]
    if not tried:
        return (
            f'the feed mixes at pH {plan.unadjusted_ph:.2f} and needs {need} to reach pH '
            f'{plan.target_ph:.2f}; '
            f'none was offered: add {need}'
        )
    return f'no {plan.direction} reaches pH {plan.target_ph:.2f} acceptably: ' + '; '.join(
        f'{(c.product_record or {}).get("name") or c.product_id}: '
        f'{c.message or c.error_code or c.status}'
        for c in tried
    )


def _water_ppm(totals, mass, volume):
    return nutrient_mg_per_litre(totals, mass, volume)


def plan_fertilizer_workflow(
    salts,
    targets,
    water,
    target_ph,
    *,
    final_volume=None,
    equilibrium=None,
    nitric=None,
    titration=None,
    stocks=None,
    acids=None,
    maximum_concentrations=None,
    ph_adjustment=None,
    remedy_options=(),
    max_remedy_evaluations=20,
    volumetric_stocks=None,
    equipment_check=None,
    deviation_ranges=None,
):
    """Run available stages; expose missing inputs and rejected stages
    separately.

    Water nutrient mg/L is mandatory ({} explicitly denotes zero
    nutrients). It is never silently promoted to a complete acid/base
    analysis. Optional configurations are mappings documented in
    docs/water-to-delivery.md. No stage performs external writes, mixing
    or equipment operation. remedy_options declares catalogue bundles,
    treated-water analyses or stock equipment alternatives. Up to
    max_remedy_evaluations scenarios are re-run with unchanged
    targets/limits; no candidate is adopted automatically.

    ph_adjustment (products, maximum_reagent_volume_litres, optional
    preferred_product_id and joint) plans the recipe and its pH reagent
    together (#74): acids or bases, with the reagent's nutrients counted
    as supply. It needs the equilibrium configuration and final_volume;
    see ph_adjustment.plan_coupled_ph. volumetric_stocks optionally
    verifies and locally refits the rounded recipe. joint requires
    explicit controls, solvent_mass_kg, reagent_solvent_fractions and
    maximum_reagent_mass_g. Its final solvent basis must match the
    equilibrium water_mass_kg. Optional starting_points are never
    accepted without verification.
    """
    if not isinstance(water, Mapping):
        raise DeliveryError('missing_field', 'explicit water nutrient concentrations are required')
    point, ph_interval = normalize_target_ph(target_ph)
    for config in (equilibrium, nitric, titration, stocks, acids, ph_adjustment):
        if config is not None and not isinstance(config, Mapping):
            raise DeliveryError('invalid_type', 'stage configurations must be mappings')
    targets = validate_targets(dict(targets), 'targets')
    water = validate_profile(dict(water), 'water')
    collision = product_name_collision(salts)
    if collision:
        raise InputError(collision)
    normalize_ranges(deviation_ranges)  # refuse an invalid setting before any fitting
    recommendation = recommend(
        salts,
        targets,
        water,
        maximum_concentrations=maximum_concentrations,
        deviation_ranges=deviation_ranges,
    )
    # One assessment: the user's limits plus the ammonium allowance
    # recommend applied (#92).
    limits = assessed_limits(maximum_concentrations, recommendation)
    recommendation.update(
        name_sources(
            assess_incidental(recommendation['rows'], limits),
            recommendation['salts'],
            salts,
            water,
        )
    )
    if recommendation['limitViolations']:
        recommendation['feasible'] = False
    output = FertilizerWorkflow(
        recommendation,
        water,
        gap_for(targets, water),
        point,
        ph_interval=ph_interval,
        deviation_ranges=deviation_ranges,
    )
    stages = output.stages

    def run(name, action):
        report(STAGE_PROGRESS.get(name, name.replace('_', ' ')))
        if ph_interval is not None and name in POINT_PH_STAGES:
            stages[name] = WorkflowStage(
                'blocked',
                error_code='unsupported_ph_interval',
                message=(
                    f'{name} plans a reagent to one pH, not an interval; use ph_adjustment '
                    'or give a single target_ph. No point was chosen from the interval.'
                ),
            )
            return None
        try:
            value = action()
        except DeliveryError as exc:
            if name == 'chemistry' and exc.code == 'missing_carbon':
                stages[name] = WorkflowStage(
                    'needs_input',
                    required_inputs=('alkalinity',),
                    error_code=exc.code,
                    message=ALKALINITY_NEEDED,
                )
            elif name in ('chemistry', 'ph_adjustment') and exc.code == OUT_OF_RANGE_CODE:
                stages[name] = WorkflowStage(
                    'not_calculated', error_code=exc.code, message=OUT_OF_RANGE
                )
            else:
                stages[name] = WorkflowStage('blocked', error_code=exc.code, message=str(exc))
            return None
        stages[name] = WorkflowStage('calculated', value=value)
        return value

    def missing(name, config, required):
        absent = tuple(
            key for key in required if config is None or key not in config or config[key] is None
        )
        if absent:
            stages[name] = WorkflowStage('needs_input', required_inputs=absent)
        return bool(absent)

    # Only a broken declared maximum blocks; a missed target is a
    # reported deviation (G25).
    stages['formulation'] = WorkflowStage(
        'blocked' if blocks(recommendation) else 'calculated',
        value=recommendation,
        error_code='infeasible_recipe' if blocks(recommendation) else None,
        message=limit_message(recommendation) if blocks(recommendation) else None,
    )
    if not blocks(recommendation):
        reasons = [
            reason
            for reason in (
                missed_message(recommendation),
                unreviewed_reason(recommendation) if recommendation['requiresReview'] else None,
            )
            if reason
        ]
        if reasons:
            stages['formulation'].status = 'requires_review'
            stages['formulation'].message = '; '.join(reasons)
    recipe = None
    if final_volume is None:
        stages['batch'] = WorkflowStage('needs_input', required_inputs=('final_volume',))
    elif not isinstance(final_volume, VolumeLitres):
        raise DeliveryError('invalid_type', 'final_volume must be VolumeLitres')
    else:
        recipe = final_solution_recipe(recommendation, final_volume)
        stages['batch'] = WorkflowStage('calculated', value=recipe)

    required = (
        'water_totals',
        'water_mass_kg',
        'water_analysis_id',
        'temperature_c',
        'phases',
    )
    if equilibrium is not None and equilibrium.get('water_balance') is not None:
        required = required[1:]  # the balanced record carries its own analytical totals
    initial_inputs = None
    if not missing('chemistry', equilibrium, required):
        if recipe is None:
            stages['chemistry'] = WorkflowStage('needs_input', required_inputs=('final_volume',))
        else:

            def chemical_states():
                nonlocal initial_inputs
                materials, records = {}, {}
                config = equilibrium
                mass = _positive(config['water_mass_kg'], 'water_mass_kg')
                solvent = SolventBasis(final_volume.value, mass)
                if (
                    not isinstance(config['water_analysis_id'], str)
                    or not config['water_analysis_id'].strip()
                ):
                    raise DeliveryError('missing_field', 'water_analysis_id is required')
                kwargs = _ph_arguments(config)
                if kwargs['carbon_boundary'] != 'closed':
                    raise DeliveryError(
                        'unsupported_carbon_boundary',
                        'calculated pH requires closed analytical inorganic carbon',
                    )
                balance = config.get('water_balance')
                # Two inventories (#84): ``analytical`` is the
                # laboratory analysis and decides targets and limits;
                # ``water_totals`` is what the chemistry uses (balanced
                # when it was closed).
                if balance is not None:
                    if not isinstance(balance, BalancedWaterAnalysis):
                        raise DeliveryError(
                            'invalid_type', 'water_balance must be a BalancedWaterAnalysis'
                        )
                    if config.get('measured_ph') is not None:
                        raise DeliveryError(
                            'contradictory_water_inputs',
                            'supply measured_ph or a prepared water_balance, not both',
                        )
                    if (
                        config.get('water_totals') is not None
                        and dict(config['water_totals']) != balance.analytical_totals
                    ):
                        raise DeliveryError(
                            'contradictory_water_inputs',
                            'water_totals differ from the water_balance analytical totals',
                        )
                    analytical = dict(balance.analytical_totals)
                    water_state = balance.state
                    water_totals = dict(balance.totals)
                elif config.get('measured_ph') is None:
                    analytical = dict(config['water_totals'])
                    water_state = calculate_equilibrium_ph(config['water_totals'], **kwargs)
                    water_totals = dict(config['water_totals'])
                else:
                    analytical = dict(config['water_totals'])
                    # Speciate at the laboratory's measured pH, as
                    # measured: its imbalance is carried as a residual
                    # charge, never closed with an ion.
                    balance = balance_water_analysis(
                        config['water_totals'],
                        measured_ph=config['measured_ph'],
                        alkalinity_eq_per_kg=config.get('alkalinity_eq_per_kg'),
                        phases=config['phases'],
                        temperature_c=config['temperature_c'],
                        analysis_id=config['water_analysis_id'],
                        below_detection=config.get('below_detection'),
                    )
                    water_state = balance.state
                    water_totals = dict(balance.totals)
                # The formulation's water mg/L must be the laboratory
                # analysis, never the balanced model.
                expected = _water_ppm(analytical, mass, final_volume.value)
                for ion in sorted(set(expected) | set(water)):
                    if not math.isclose(
                        expected.get(ion, 0), water.get(ion, 0), rel_tol=1e-6, abs_tol=1e-6
                    ):
                        raise DeliveryError(
                            'inconsistent_water_analysis',
                            f'nutrient ppm and molal water disagree for {ion}',
                        )
                library = {p['id']: p for p in load_library()['salts']}
                for supplied in salts:
                    if 'grade' in supplied:
                        reference, resolved = _graded(supplied, library)
                        materials[supplied['name']] = resolved
                        library[supplied['id']] = reference
                        continue
                    reference = library.get(supplied.get('id'))
                    if reference is not None:
                        # A catalogue id is a claim to be that
                        # pre-filled material, unchanged.
                        if any(
                            supplied.get(key) != reference.get(key)
                            for key in ('name', 'formula', 'elements')
                        ):
                            raise DeliveryError(
                                'product_chemistry_mismatch',
                                'supplied products must retain catalogue identity and assay',
                            )
                    else:
                        # A material of its own: its formula, ions or
                        # analysis define it (Task 11).
                        material_chemistry(supplied)
                        library[supplied.get('id')] = supplied
                    records[supplied['name']] = supplied
                doses = {}
                for salt in recipe.salts:
                    product = library.get(salt.salt_id)
                    if product is None or product['name'] != salt.name:
                        raise DeliveryError(
                            'product_chemistry_mismatch',
                            'chemistry requires the supplied product records',
                        )
                    doses[salt.name] = doses.get(
                        salt.name, 0
                    ) + solvent.grams_per_litre_to_grams_per_kg_water(salt.dose.value)
                totals = dict(water_totals)
                for basis, amount in _dose_totals(doses, materials, records).items():
                    totals[basis] = totals.get(basis, 0) + amount
                kwargs['residual_charge'] = balance.residual_charge_eq if balance else 0.0
                mixed = calculate_equilibrium_ph(totals, **kwargs)
                initial_inputs = _mix_inputs(totals, **kwargs)
                return {
                    'water': water_state,
                    'mixed': mixed,
                    'product_doses_g_per_kg_water': doses,
                    'materials': materials,
                    'products': records,
                    'water_analysis_id': config['water_analysis_id'],
                    'carbon_boundary': kwargs['carbon_boundary'],
                    'water_totals': water_totals,
                    'analytical_water_totals': analytical,
                    'water_balance': balance,
                    'residual_charge_eq': kwargs['residual_charge'],
                    'water_input_notes': config.get('water_input_notes', []),
                    'concentration_basis': config.get(
                        'concentration_basis',
                        {
                            'status': 'declared',
                            'water_kg_per_litre': mass / final_volume.value,
                            'uncertainty': 'not supplied',
                            'note': 'Final solvent inventory includes carrier and '
                            'dissolved hydrate water.',
                        },
                    ),
                }

            run('chemistry', chemical_states)
            _not_planned(stages['chemistry'])

    if not missing(
        'nitric',
        nitric,
        ('reagent', 'reagent_channel_id', 'maximum_reagent_volume'),
    ):
        if stages['chemistry'].status not in USABLE:
            stages['nitric'] = WorkflowStage(
                'blocked',
                error_code='chemistry_required',
                message='complete calculated chemistry is required',
            )
        else:
            run(
                'nitric',
                lambda: plan_equilibrium_delivery(
                    recipe,
                    water_mass_kg=equilibrium['water_mass_kg'],
                    water_totals=stages['chemistry'].value['water_totals'],
                    analytical_water_totals=stages['chemistry'].value['analytical_water_totals'],
                    water_analysis_id=equilibrium['water_analysis_id'],
                    initial_ph=stages['chemistry'].value['mixed'].ph,
                    target_ph=target_ph,
                    targets=targets,
                    temperature_c=equilibrium['temperature_c'],
                    phases=equilibrium['phases'],
                    maximum_concentrations=limits,
                    maximum_nutrient_error_percent=nitric.get('maximum_nutrient_error_percent'),
                    **{
                        key: nitric[key]
                        for key in ('reagent', 'reagent_channel_id', 'maximum_reagent_volume')
                    },
                ),
            )
            if (
                stages['nitric'].value is not None
                and stages['nitric'].value.incidental_assessment['requiresReview']
            ):
                stages['nitric'].status = 'requires_review'

    if not missing(
        'titration', titration, ('water_analysis', 'curve', 'reagent', 'maximum_reagent_volume')
    ):
        if recipe is None:
            stages['titration'] = WorkflowStage('needs_input', required_inputs=('final_volume',))
        elif blocks(recommendation):
            stages['titration'] = WorkflowStage(
                'blocked', error_code='infeasible_recipe', message=limit_message(recommendation)
            )
        else:

            def titration_plan():
                if not isinstance(titration['water_analysis'], Mapping):
                    raise DeliveryError(
                        'invalid_type', 'titration water_analysis must be a mapping'
                    )
                if titration['water_analysis'].get('ions') != water:
                    raise DeliveryError(
                        'inconsistent_water_analysis',
                        'titration water ions must match formulation water',
                    )
                plan = plan_ph(
                    titration['water_analysis'],
                    titration['curve'],
                    titration['reagent'],
                    target_ph,
                    final_volume,
                    titration['maximum_reagent_volume'],
                    {row['symbol']: row['final'] for row in recommendation['rows']},
                    targets,
                )
                # Only the change the reagent makes is judged (G25), and
                # only against a percent the caller declares: no
                # default.
                percent = declared_error_percent(titration.get('maximum_nutrient_error_percent'))
                before = {row['symbol']: row['final'] for row in recommendation['rows']}
                moved = reagent_shift_exceeds(before, plan.rows, percent)
                if moved:
                    raise DeliveryError(
                        'nutrient_tolerance_exceeded',
                        f'titration dose moves {", ".join(moved)} by more than the declared '
                        f'{percent:g} % of the target',
                    )
                if assess_incidental(plan.rows, limits)['limitViolations']:
                    raise DeliveryError(
                        'nutrient_limit_exceeded',
                        'titration dose exceeds an explicit nutrient maximum',
                    )
                return plan

            plan = run('titration', titration_plan)
            if plan is not None and assess_incidental(plan.rows, limits)['requiresReview']:
                stages['titration'].status = 'requires_review'

    if not missing(
        'acid_selection',
        acids,
        ('products', 'maximum_reagent_volume_litres'),
    ):
        if (
            not isinstance(acids['products'], (list, tuple))
            or not acids['products']
            or any(
                not isinstance(p, Mapping) or p.get('chemicalFormula') not in ('HNO3', 'H3PO4')
                for p in acids['products']
            )
        ):
            stages['acid_selection'] = WorkflowStage(
                'blocked',
                error_code='unsupported_standard_acid',
                message='Standard fertigation workflow accepts only nitric (HNO3) and '
                'phosphoric (H3PO4) products.',
            )
        elif stages['chemistry'].status not in USABLE:
            stages['acid_selection'] = WorkflowStage('blocked', error_code='chemistry_required')
        elif blocks(recommendation):
            stages['acid_selection'] = WorkflowStage(
                'blocked', error_code='infeasible_recipe', message=limit_message(recommendation)
            )
        else:
            state = stages['chemistry'].value['mixed']
            selection = run(
                'acid_selection',
                lambda: plan_acid_options(
                    state.totals,
                    state.ph,
                    target_ph,
                    products=acids['products'],
                    water_mass_kg=equilibrium['water_mass_kg'],
                    final_volume_litres=final_volume.value,
                    achieved={row['symbol']: row['final'] for row in recommendation['rows']},
                    targets=targets,
                    maximum_nutrient_error_percent=acids.get('maximum_nutrient_error_percent'),
                    maximum_reagent_volume_litres=acids['maximum_reagent_volume_litres'],
                    preferred_product_id=acids.get('preferred_product_id'),
                    phases=equilibrium['phases'],
                    maximum_concentrations=limits,
                ),
            )
            if selection is not None and selection.selected_product_id is None:
                stages['acid_selection'] = WorkflowStage(
                    'blocked', value=selection, error_code='no_acceptable_acid'
                )

    if not missing('ph_adjustment', ph_adjustment, ('products', 'maximum_reagent_volume_litres')):
        if stages['chemistry'].error_code in PH_NOT_PLANNED:
            stages['ph_adjustment'] = WorkflowStage(
                stages['chemistry'].status,
                error_code=stages['chemistry'].error_code,
                message=stages['chemistry'].message,
            )
        elif stages['chemistry'].status not in USABLE:
            stages['ph_adjustment'] = WorkflowStage(
                'blocked',
                error_code='chemistry_required',
                message='complete calculated chemistry is required',
            )
        else:
            water_totals = stages['chemistry'].value['water_totals']
            mass = equilibrium['water_mass_kg']
            kwargs = _ph_arguments(equilibrium)

            kwargs['residual_charge'] = stages['chemistry'].value['residual_charge_eq']

            def mix(candidate):
                nonlocal initial_inputs
                doses = {}
                for salt in final_solution_recipe(candidate, final_volume).salts:
                    doses[salt.name] = doses.get(salt.name, 0) + salt.mass.value / mass
                totals = dict(water_totals)
                for basis, amount in _dose_totals(
                    doses,
                    stages['chemistry'].value['materials'],
                    stages['chemistry'].value['products'],
                ).items():
                    totals[basis] = totals.get(basis, 0) + amount
                # Only the first (unadjusted) mix may reuse chemistry.
                # Refits and independent checks always solve afresh.
                previous, initial_inputs = initial_inputs, None
                if previous is not None and previous == _mix_inputs(totals, **kwargs):
                    # Keep the two public stages' mutable results independent.
                    return deepcopy(stages['chemistry'].value['mixed'])
                return calculate_equilibrium_ph(totals, **kwargs)

            plan = run(
                'ph_adjustment',
                lambda: plan_coupled_ph(
                    salts,
                    targets,
                    water,
                    ph_interval if ph_interval is not None else target_ph,
                    products=ph_adjustment['products'],
                    mix=mix,
                    water_mass_kg=mass,
                    final_volume_litres=final_volume.value,
                    maximum_reagent_volume_litres=ph_adjustment['maximum_reagent_volume_litres'],
                    preferred_product_id=ph_adjustment.get('preferred_product_id'),
                    joint=ph_adjustment.get('joint'),
                    correct_mixed_ph=ph_adjustment.get('correct_mixed_ph', False),
                    water_components=water_totals,
                    residual_charge=stages['chemistry'].value['residual_charge_eq'],
                    phases=equilibrium['phases'],
                    maximum_concentrations=maximum_concentrations,
                ),
            )
            _not_planned(stages['ph_adjustment'])
            if plan is not None:
                if ph_interval is not None:
                    # The bound the plan aimed at (or the mix's own pH when it was inside
                    # the interval); target_ph itself stays the interval that was asked.
                    output.target_ph = plan.target_ph
                chosen = plan.selected
                if chosen is None and plan.direction == 'none' and not plan.candidates:
                    recommendation = plan.unadjusted_recommendation
                    violations = assess_incidental(
                        recommendation['rows'],
                        assessed_limits(maximum_concentrations, recommendation),
                    )['limitViolations']
                    stages['ph_adjustment'] = WorkflowStage(
                        'blocked' if violations else 'calculated',
                        value=plan,
                        error_code='nutrient_limit_exceeded' if violations else None,
                        message='the recipe exceeds an explicit nutrient maximum'
                        if violations
                        else no_reagent_message(plan),
                    )
                elif chosen is None:
                    stages['ph_adjustment'] = WorkflowStage(
                        'blocked',
                        value=plan,
                        error_code='no_acceptable_reagent',
                        message=no_reagent_message(plan),
                    )
                elif assess_incidental(
                    chosen.recommendation['rows'],
                    assessed_limits(maximum_concentrations, chosen.recommendation),
                )['limitViolations']:
                    # Final acceptance on the laboratory basis: a hard
                    # limit is never downgraded to review.
                    stages['ph_adjustment'] = WorkflowStage(
                        'blocked',
                        value=plan,
                        error_code='nutrient_limit_exceeded',
                        message='the selected plan exceeds an explicit nutrient maximum',
                    )
                elif not chosen.recommendation['feasible'] or chosen.status == 'requires_review':
                    stages['ph_adjustment'].status = 'requires_review'
                    missed = ', '.join(
                        f'{_miss(u)} ({u["reason"]})'
                        for u in chosen.recommendation.get('unmetTargets', [])
                    )
                    stages['ph_adjustment'].message = '; '.join(
                        filter(
                            None, [chosen.message, f'targets missed: {missed}' if missed else None]
                        )
                    )

    if not missing(
        'stocks',
        stocks,
        ('injection_ratio', 'tanks', 'compatibility_rules', 'solubility_limits', 'temperature'),
    ):
        if recipe is None:
            stages['stocks'] = WorkflowStage('needs_input', required_inputs=('final_volume',))
        else:
            run(
                'stocks',
                lambda: plan_stocks(
                    recipe,
                    stocks['injection_ratio'],
                    stocks['tanks'],
                    stocks['compatibility_rules'],
                    stocks['solubility_limits'],
                    stocks['temperature'],
                    products=[s for s in salts if s.get('id')],
                    mixture_model=stocks.get('mixture_model'),
                    max_assignments=stocks.get('max_assignments', 100000),
                ),
            )

    stock_stage = stages.get('stocks')
    if (
        stock_stage is not None
        and stock_stage.value is not None
        and stock_stage.status == 'calculated'
    ):
        if not stock_stage.value.mixture_approved:
            stock_stage.status = 'requires_review'
            stock_stage.message = (
                'Separation assignment only; stock mixture applicability is unqualified.'
            )
            unverified = stock_stage.value.unverified
            missing_limits = [
                u['salt_id'] for u in unverified if u['aspect'] == 'solubility_limit'
            ]
            missing_basis = [
                u['salt_id'] for u in unverified if u['aspect'] == 'concentration_basis'
            ]
            missing_conversion = [
                u['salt_id'] for u in unverified if u['aspect'] == 'water_conversion'
            ]
            if missing_conversion:
                names = ', '.join(missing_conversion)
                stock_stage.message += f' No applicable water-to-solution conversion for {names}.'
            if missing_limits:
                names = ', '.join(missing_limits)
                celsius = stock_stage.value.temperature.value
                stock_stage.message += (
                    f' No recorded solubility limit covers {celsius:g} °C for {names}; '
                    'the quantities are kept and unverified.'
                )
            if missing_basis:
                names = ', '.join(missing_basis)
                stock_stage.message += (
                    f' The solubility concentration basis is unstated for {names}.'
                )

    output.maximum_concentrations = dict(maximum_concentrations or {})
    chemistry_stage = stages.get('chemistry')
    if (
        chemistry_stage is not None
        and chemistry_stage.status in USABLE
        and chemistry_stage.value['water_balance']
    ):
        _review_water_basis(
            output, equilibrium['water_mass_kg'], final_volume.value, maximum_concentrations
        )
    if volumetric_stocks is not None:
        from .batch_volumetric_stocks import verify_batch_stock_delivery

        plan = stages['ph_adjustment'].value
        chosen = getattr(plan, 'selected', None)
        if chosen is None:
            stages['volumetric_stocks'] = WorkflowStage(
                'blocked',
                error_code='ph_recipe_required',
                message='Select a pH-adjusted recipe for rounded stock verification.',
            )
        else:
            dry_caps = (ph_adjustment.get('joint') or {}).get('maximum_reagent_mass_g', {})
            reagent_maximum = (
                1000 * ph_adjustment['maximum_reagent_volume_litres']
                if chosen.reagent_volume_litres is not None
                else dry_caps.get(chosen.product_id, math.inf)
            )
            rounded = run(
                'volumetric_stocks',
                lambda: verify_batch_stock_delivery(
                    chosen,
                    stages['chemistry'].value,
                    equilibrium,
                    final_volume.value,
                    targets,
                    output.target_ph if ph_interval is not None else target_ph,
                    maximum_concentrations,
                    volumetric_stocks,
                    reagent_maximum=reagent_maximum,
                ),
            )
            if rounded is not None and 'reagent_limit_exceeded' not in rounded:
                dose = rounded['reagent']
                liquid = dose['volume_ml']
                rounded['reagent_limit_exceeded'] = (
                    liquid if liquid is not None else dose['grams']
                ) > reagent_maximum
            if rounded is not None and (
                rounded['reagent_limit_exceeded']
                or rounded['limit_violations']
                or rounded['missed_targets']
                or not rounded['ph_within_tolerance']
            ):
                stages['volumetric_stocks'].status = 'blocked'
                stages[
                    'volumetric_stocks'
                ].message = 'Rounded delivery misses declared nutrient, dose or pH requirements.'

    request = dict(
        salts=salts,
        targets=targets,
        water=water,
        target_ph=target_ph,
        final_volume=final_volume,
        equilibrium=equilibrium,
        nitric=nitric,
        titration=titration,
        stocks=stocks,
        acids=acids,
        maximum_concentrations=maximum_concentrations,
        ph_adjustment=ph_adjustment,
    )
    if volumetric_stocks is not None:
        request['volumetric_stocks'] = volumetric_stocks
    if deviation_ranges is not None:
        request['deviation_ranges'] = deviation_ranges
    if equipment_check is not None:
        if not callable(equipment_check):
            raise DeliveryError('invalid_type', 'equipment_check must be callable')
        request['equipment_check'] = equipment_check
    output.remedies = evaluate_remedies(
        output, request, remedy_options, max_remedy_evaluations, plan=plan_fertilizer_workflow
    )
    output.canonical_result = CanonicalResult.capture(
        output,
        dict(
            **request,
            remedy_options=remedy_options,
            max_remedy_evaluations=max_remedy_evaluations,
            **(
                {'equipment_declaration': getattr(equipment_check, 'declaration', None)}
                if equipment_check is not None
                else {}
            ),
        ),
    )
    return output


def _review_water_basis(output, mass, volume, maximum_concentrations):
    """Record laboratory and balanced water side by side; flag limits
    the balancing alone would flip (#84).
    """
    stages, chemistry = output.stages, output.stages['chemistry'].value
    balance = chemistry['water_balance']
    analytical = _water_ppm(chemistry['analytical_water_totals'], mass, volume)
    modelled = _water_ppm(chemistry['water_totals'], mass, volume)
    finals = {'formulation': output.recommendation['rows']}
    if stages.get('nitric') and stages['nitric'].value is not None:
        finals['nitric'] = stages['nitric'].value.rows
    if stages.get('titration') and stages['titration'].value is not None:
        finals['titration'] = stages['titration'].value.rows
    plan = stages['ph_adjustment'].value if stages.get('ph_adjustment') else None
    if plan is not None and plan.selected is not None:
        finals['ph_adjustment'] = plan.selected.recommendation['rows']
    findings = {}
    for name, rows in finals.items():
        found = assess_water_basis(rows, maximum_concentrations, analytical, modelled)
        if found:
            findings[name] = found
            stage = stages[name]
            # Review never downgrades a hard failure: only a passing
            # stage moves to review.
            if stage.status == 'calculated':
                stage.status = 'requires_review'
            stage.message = '; '.join(
                filter(None, [stage.message] + [f['message'] for f in found])
            )
    output.water_basis = {
        'decisionBasis': 'laboratory analysis',
        'analysisId': chemistry['water_analysis_id'],
        'balanceIon': balance.balance_ion,
        'imbalancePercent': balance.imbalance_percent,
        'residualChargeEq': balance.residual_charge_eq,
        'reconciliation': balance.reconciliation,
        'fixed': list(balance.fixed),
        'belowDetectionMolal': dict(balance.below_detection),
        'balanceIonUncertaintyPercent': balance.balance_ion_uncertainty_percent,
        'dilutionFraction': balance.dilution_fraction,
        'measuredPh': balance.measured_ph,
        'analyticalPpm': analytical,
        'modelledPpm': modelled,
        'adjustmentPpm': {
            ion: modelled.get(ion, 0.0) - analytical.get(ion, 0.0)
            for ion in sorted(set(analytical) | set(modelled))
            if abs(modelled.get(ion, 0.0) - analytical.get(ion, 0.0)) > 1e-9
        },
        'findings': findings,
    }
