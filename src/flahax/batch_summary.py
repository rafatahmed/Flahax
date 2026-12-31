# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The batch summary: what is weighed, the pH, chemistry, EC, tank and status
record that every report, sheet and command line reads."""

from copy import deepcopy
from dataclasses import asdict

from . import __version__
from .canonical_result import result_statuses, seal_summary
from .delivery_contracts import DeliveryError
from .deviation_ranges import assessment as range_assessment
from .evaluated_remedies import weighed_recommendation
from .fertilizer_workflow import (
    OUT_OF_RANGE_CODE,
    PH_NOT_PLANNED,
    missed_message,
    unreviewed_reason,
)
from .inputs import finite
from .irrigation_ec import QUALIFIER, calculate_ec_from_totals
from .nutrient_acceptance import excused_rows, review_rows
from .requirement_fit import RELATIVE_TOLERANCE, ZERO_TARGET_TOLERANCE_MG_PER_L, met
from .result_wording import (
    extra_tank_note,
    requested_ec_note,
    status_explanations,
    reagent_preparation,
    inside_range,
    missed_target,
)
from .saturation_policy import assess_saturation, risk_warnings
from .status_matrix import assemble, extend, finding
from .stock_solubility import (
    SINGLE_SALT,
    check_stock_solubility,
    exceeds_message,
    load_solubility_table,
    unverified_basis_note,
    unverified_temperature_note,
)
from .tank_grouping import group_tanks


def _interval_record(interval, plan=None):
    """The summary's account of an acceptable pH interval, or None for a point target."""
    if not interval:
        return None
    return dict(
        low=interval[0],
        high=interval[1],
        aimed_at=None if plan is None else plan.target_ph,
        reagent_needed=None if plan is None else plan.direction != 'none',
        rule='Nearest bound, never a midpoint; a mix already inside needs no reagent.',
    )


def _stage(stage):
    return dict(
        status=stage.status,
        error_code=stage.error_code,
        message=stage.message,
        required_inputs=list(stage.required_inputs),
    )


def _water_ppm(workflow):
    """The analysed water's mg/L at the final volume."""
    basis = getattr(workflow, 'water_basis', None)
    return dict(basis['analyticalPpm'] if basis else workflow.water)


def _water_and_limits(workflow, recipe):
    """Laboratory and modelled water side by side, and every declared
    limit decided on the laboratory basis.
    """
    basis = getattr(workflow, 'water_basis', None)
    water = dict(
        decision_basis='laboratory analysis',
        analysis_mg_per_litre=_water_ppm(workflow),
        modelled_mg_per_litre=dict(basis['modelledPpm']) if basis else None,
        adjustment_mg_per_litre=dict(basis['adjustmentPpm']) if basis else {},
        balance_ion=basis['balanceIon'] if basis else None,
        reconciliation=basis['reconciliation'] if basis else None,
        balance_ion_uncertainty_percent=basis['balanceIonUncertaintyPercent'] if basis else None,
        below_detection=sorted(basis['belowDetectionMolal']) if basis else [],
        imbalance_percent=basis['imbalancePercent'] if basis else None,
        measured_ph=basis['measuredPh'] if basis else None,
        dilution_fraction=basis['dilutionFraction'] if basis else None,
    )
    finals = {row['symbol']: row['final'] for row in recipe['rows']}
    limits = []
    for ion, limit in sorted((getattr(workflow, 'maximum_concentrations', None) or {}).items()):
        lab = finals.get(ion, 0.0)
        model = (
            lab - basis['analyticalPpm'].get(ion, 0.0) + basis['modelledPpm'].get(ion, 0.0)
            if basis
            else None
        )
        exceeds = lab > limit + 1e-12
        flips = model is not None and (model > limit + 1e-12) != exceeds
        limits.append(
            dict(
                symbol=ion,
                maximumPpm=limit,
                analyticalPpm=lab,
                modelledPpm=model,
                decision='exceeds_limit' if exceeds else 'within_limit',
                basis='laboratory analysis',
                balancingChangesDecision=flips,
                note=(
                    f'{ion}: {lab:.4g} mg/L on the laboratory analysis is '
                    f'{"above" if exceeds else "within"} the '
                    f'{limit:g} mg/L maximum; the charge-balanced model gives {model:.4g} mg/L. '
                    f'The decision uses the '
                    'laboratory value; check the analysis.'
                )
                if flips
                else None,
            )
        )
    return water, limits


def declared_tanks(available_tanks, tank_capacities_litres):
    """``(available tanks, capacities in litres, declared)``: the tanks a
    grower states, validated; two tanks are assumed, and ``declared`` is
    false, when none are stated (D3).
    """
    capacities = _tank_capacities(tank_capacities_litres)
    declared = available_tanks is not None or bool(capacities)
    if available_tanks is None:
        available_tanks = len(capacities) or 2
    if type(available_tanks) is not int or available_tanks < 1:
        raise DeliveryError('invalid_value', 'available_tanks must be a positive integer')
    if capacities and len(capacities) != available_tanks:
        raise DeliveryError(
            'invalid_value',
            f'{len(capacities)} tank capacities were given for {available_tanks} available tanks',
        )
    return available_tanks, capacities, declared


class EquipmentCheck:
    """Judge a workflow's recipe against the declared equipment, as the
    batch report does, so the equipment search can see a miss (D4).

    Called with a workflow, it returns None when the recipe fits or
    ``{error_code, message}`` for the first problem: too many tanks, a
    tank too small for its stock, or a stock above its recorded
    solubility. ``declaration`` is the saved record of the equipment.
    """

    def __init__(
        self,
        products,
        *,
        rules,
        injection_ratio,
        temperature_c,
        available_tanks,
        tank_capacities_litres,
        batch_litres,
    ):
        tanks, capacities, declared = declared_tanks(available_tanks, tank_capacities_litres)
        self._products = products
        self._rules = rules
        self._ratio = injection_ratio
        self._temperature = temperature_c
        self._tanks = tanks
        self._capacities = capacities
        self._litres = batch_litres
        self.declaration = dict(
            available_tanks=tanks,
            available_tanks_declared=declared,
            tank_capacities_litres=capacities,
            injection_ratio=injection_ratio,
            temperature_c=temperature_c,
            batch_litres=batch_litres,
        )

    def __call__(self, workflow):
        """None when the workflow's recipe fits the equipment, else the first problem."""
        try:
            salts = weighed_recommendation(workflow)['salts']
            grouping = group_tanks(salts, self._products, rules=self._rules)
        except DeliveryError as exc:
            return dict(error_code=exc.code, message=str(exc))
        if len(grouping.tanks) > self._tanks:
            return dict(
                error_code='too_many_tanks', message=extra_tank_note(grouping, self._tanks)
            )
        stock_litres = self._litres / self._ratio
        for tank, capacity in zip(grouping.tanks, self._capacities):
            if stock_litres > capacity:
                return dict(
                    error_code='tank_too_small',
                    message=f'Tank {tank.name} cannot hold {stock_litres:g} L of stock.',
                )
        rows = check_stock_solubility(
            grouping.tanks,
            self._ratio,
            self._temperature,
            table=load_solubility_table(),
            products=self._products,
        )
        for row in rows:
            if row.status == 'exceeds':
                return dict(
                    error_code='solubility_exceeded',
                    message=exceeds_message(row, self._temperature),
                )
        return None


def _tank_capacities(values):
    """The declared tank capacities in litres, validated, as floats."""
    if values is None:
        return []
    if isinstance(values, (str, bytes)) or not hasattr(values, '__iter__'):
        raise DeliveryError('invalid_type', 'tank capacities must be a list of litres')
    capacities = []
    for value in values:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not finite(value)
            or value <= 0
        ):
            raise DeliveryError(
                'invalid_value', f'a tank capacity must be a positive finite number, got {value!r}'
            )
        capacities.append(float(value))
    return capacities


def _joint_record(result):
    """The joint fit of one reagent, without its dose maps: status,
    caveats and charge residual.
    """
    if result is None:
        return None
    return {
        key: result[key]
        for key in (
            'status',
            'accepted',
            'globalOptimalityProven',
            'reason',
            'chargeResidual',
            'chargeTolerance',
            'finalPh',
            'stationarityResidual',
            'iterations',
            'evaluations',
        )
        if key in result
    }


def _ph_record(workflow, ph_stage, plan, chosen):
    """The pH section of the summary: the plan, its candidates and the skipped products."""
    ph = None
    if plan is not None:

        def candidate(c):
            name = (c.product_record or {}).get('name') or c.product_id
            return dict(
                product_id=c.product_id,
                product=name,
                formula=c.formula,
                direction=c.direction,
                status=c.status,
                volume_ml_per_batch=None
                if c.reagent_volume_litres is None
                or (c.product_record or {}).get('physicalForm') == 'solid'
                else 1000 * c.reagent_volume_litres,
                mass_g_per_batch=c.reagent_mass_g,
                nutrient_contribution=c.nutrient_contribution,
                message=c.message,
                joint=_joint_record(c.joint_result),
            )

        # mixed_ph: the weighed recipe without its reagent (the refit
        # when a reagent is chosen, #107).
        weighed = (
            chosen.mixed.ph
            if chosen is not None and chosen.mixed is not None
            else plan.unadjusted_ph
        )
        ph = dict(
            status=ph_stage.status,
            message=ph_stage.message,
            direction=plan.direction,
            unadjusted_ph=plan.unadjusted_ph,
            mixed_ph=weighed,
            target_ph=plan.target_ph,
            interval=_interval_record(plan.interval, plan),
            selected=candidate(chosen) if chosen is not None else None,
            candidates=[candidate(c) for c in plan.candidates if c.status != 'not_applicable'],
            skipped=[candidate(c) for c in plan.candidates if c.status == 'not_applicable'],
        )
    elif ph_stage is not None and ph_stage.error_code in PH_NOT_PLANNED:
        # A product that cannot be modelled: the nutrients stand, no
        # reagent is planned; the sheet names it.
        ph = dict(
            status=ph_stage.status,
            direction=None,
            unadjusted_ph=None,
            mixed_ph=None,
            target_ph=workflow.target_ph,
            interval=_interval_record(workflow.ph_interval),
            selected=None,
            candidates=[],
            message=ph_stage.message,
        )
    return ph


def _chemistry_and_ec(workflow, plan, chosen, rejected):
    """The weighed recipe state, its chemistry and the EC estimate; never a rejected candidate."""
    state = None
    chemistry = ec = None
    chem = workflow.stages.get('chemistry')
    unadjusted_state = getattr(plan, 'unadjusted_state', None)
    state_available = (
        plan is None
        or (chosen is not None and chosen.mixed is not None and chosen.target is not None)
        or (chosen is None and unadjusted_state is not None)
    )
    if not state_available:
        ec = dict(
            status='not_supported',
            ec25_ms_cm=None,
            reason='weighed_recipe_state_unavailable',
            qualifier=(
                'Weighed recipe chemistry is unavailable; rejected candidates are not substitutes.'
            ),
        )
    if chem is not None and chem.status in ('calculated', 'requires_review') and state_available:
        mixed = (
            chosen.mixed
            if chosen is not None and chosen.mixed is not None
            else unadjusted_state
            if unadjusted_state is not None
            else chem.value['mixed']
        )
        state = chosen.target if chosen is not None else mixed
        assessment = assess_saturation(state)
        chemistry = dict(
            state_basis=(
                'selected_recipe'
                if chosen is not None
                else 'unadjusted_recipe'
                if unadjusted_state is not None
                else 'initial_workflow'
            ),
            rejected_candidate_diagnostics=(
                dict(
                    product_id=rejected.product_id,
                    mixed_ph=rejected.mixed.ph if rejected.mixed is not None else None,
                    target_ph=rejected.target.ph,
                    phase_assessment=assess_saturation(rejected.target),
                    state_basis='rejected_candidate_not_weighed',
                )
                if rejected is not None
                else None
            ),
            water_ph=chem.value['water'].ph,
            mixed_ph=mixed.ph,
            final_ph=state.ph,
            phase_assessment=assessment,
            ionic_strength=state.ionic_strength,
            # Dissolved species and predicted precipitate, apart from the nutrient totals (Q12).
            species_mol_per_kg=dict(
                sorted(
                    ((name, amount) for name, amount in state.species.items() if amount > 1e-12),
                    key=lambda item: -item[1],
                )
            ),
            precipitated_mol_per_kg={
                name: amount for name, amount in state.precipitated.items() if amount > 0
            },
            risk=[dict(phase=p, si=si) for p, si in assessment['risk']],
            information=[
                dict(phase=p, si=si, basis=basis) for p, si, basis in assessment['information']
            ],
            advisories=assessment['advisories'],
            solids=assessment['solids'],
            indices=sorted(
                (
                    [p, si]
                    for p, si in state.saturation_indices.items()
                    if isinstance(si, float) and si > -1
                ),
                key=lambda item: -item[1],
            ),
        )
        try:
            result = calculate_ec_from_totals(
                state.totals,
                solution_id='batch',
                ph_mode='supplied',
                ph=state.ph,
                phase_policy='dissolved',
            )
            ec = asdict(result)
        except DeliveryError as exc:
            ec = dict(status='not_supported', ec25_ms_cm=None, ph=state.ph, message=str(exc))
    return state, chemistry, ec


def assumed_note(message, declared):
    """The message, with the tank count named as assumed when the grower
    declared none.
    """
    if declared:
        return message
    return message + ' Two tanks were assumed; none declared.'


# The stages whose review restates the recipe's target fit.
TARGET_FIT_STAGES = ('formulation', 'ph_adjustment')


def _target_reasons(recipe, deviation, water=None, amounts=None):
    """Why the weighed recipe needs target-fit review: the misses outside the
    acceptable ranges, and the incidental nutrients with no declared maximum
    for the part the products add beyond the stated amounts. Either is None.
    """
    inside = {
        r['symbol'] for r in (deviation or {}).get('assessment', []) if r['position'] == 'inside'
    }
    missed = missed_message(
        dict(recipe, rows=[r for r in recipe['rows'] if r['symbol'] not in inside])
    )
    return missed, unreviewed_reason(recipe, water, amounts)


def _ph_findings(ph_stage, plan):
    """The findings of the pH stage: what the model cannot plan, what the
    plan misses, or what the equipment and declared maxima forbid.

    A review status of the stage adds no finding: its message restates the
    misses and incidental nutrients of the chosen recipe, which target fit
    already assesses with the acceptable ranges (the stage judges strictly).
    """
    if ph_stage is None:
        return [
            finding(
                'model_basis',
                'requires_review',
                'ph_not_planned',
                'pH was not planned: measure it after mixing and adjust before use.',
            )
        ]
    code, message = ph_stage.error_code, ph_stage.message or ''
    if code in PH_NOT_PLANNED:
        return [
            finding(
                'model_basis',
                'requires_review',
                'activity_model_out_of_range' if code == OUT_OF_RANGE_CODE else 'ph_not_planned',
                message or 'pH was not planned',
            )
        ]
    if ph_stage.status == 'calculated':
        return []
    if ph_stage.status == 'requires_review':
        return []
    if code == 'nutrient_limit_exceeded':
        return [finding('target_fit', 'blocked', 'nutrient_limit_exceeded', message)]
    if code == 'no_acceptable_reagent' and plan is not None:
        reasons = {c.error_code for c in plan.candidates if c.status == 'rejected'}
        if reasons and reasons <= {'dose_limit_exceeded', 'nutrient_limit_exceeded'}:
            found = []
            if 'dose_limit_exceeded' in reasons:
                found.append(
                    finding('preparation', 'does_not_fit', 'reagent_dose_over_limit', message)
                )
            if 'nutrient_limit_exceeded' in reasons:
                found.append(finding('target_fit', 'blocked', 'nutrient_limit_exceeded', message))
            return found
    detail = f'{message} ({code})' if code else message
    return [
        finding(
            'model_basis', 'requires_review', 'ph_plan_unverified', detail or 'no pH plan verified'
        )
    ]


def _volumetric_findings(stage):
    """The findings of a blocked rounded-stock verification: no pH recipe is a
    model-basis review, a reagent over its limit is preparation, and a
    broken maximum or a rounded delivery that misses its declared targets or
    pH blocks.
    """
    message = stage.message or 'rounded stock verification failed'
    if stage.error_code == 'ph_recipe_required':
        return [finding('model_basis', 'requires_review', 'ph_recipe_required', message)]
    value = stage.value or {}
    found = []
    if value.get('reagent_limit_exceeded'):
        found.append(finding('preparation', 'does_not_fit', 'reagent_dose_over_limit', message))
    if value.get('limit_violations'):
        found.append(finding('target_fit', 'blocked', 'declared_maximum_exceeded', message))
    if value.get('missed_targets') or value.get('ph_within_tolerance') is False:
        # The grower asked for a verified rounded preparation and its declared requirements
        # are missed: the quantities stay diagnostic, so this holds the recipe.
        found.append(
            finding('target_fit', 'blocked', 'rounded_delivery_requirements_missed', message)
        )
    return found or [finding('model_basis', 'requires_review', 'ph_plan_unverified', message)]


def _stage_review_findings(workflow):
    """Review findings of the stages other than formulation and pH."""
    found = []
    for name in ('nitric', 'titration', 'acid_selection'):
        stage = workflow.stages.get(name)
        if stage is not None and stage.status == 'requires_review':
            found.append(
                finding(
                    'target_fit',
                    'requires_review',
                    'incidental_no_maximum',
                    f'{name}: {stage.message or "incidental nutrients need review"}',
                )
            )
    chemistry = workflow.stages.get('chemistry')
    if chemistry is not None and chemistry.status == 'requires_review':
        found.append(
            finding(
                'target_fit',
                'requires_review',
                'water_basis_finding',
                chemistry.message or 'the laboratory-basis assessment found a difference',
            )
        )
    return found


def _tank_plan(
    recipe,
    products,
    rules,
    injection_ratio,
    temperature_c,
    available_tanks,
    tank_capacities_litres,
    litres,
):
    """The stock tank assignment, its single-product solubility and the declared equipment."""
    available_tanks, capacities, declared = declared_tanks(available_tanks, tank_capacities_litres)
    grouping = group_tanks(recipe['salts'], products, rules=rules)
    solubility = check_stock_solubility(
        grouping.tanks,
        injection_ratio,
        temperature_c,
        table=load_solubility_table(),
        products=products,
    )
    tanks = dict(
        source=grouping.source,
        required_tanks=len(grouping.tanks),
        available_tanks=available_tanks,
        available_tanks_declared=declared,
        equipment=dict(capacities_litres=capacities, fit=[]),
        mixture_approved=False,
        injection_ratio=injection_ratio,
        temperature_c=temperature_c,
        solubility_checked=bool(solubility)
        and all(r.status in {'ok', 'exceeds'} for r in solubility),
        reagent_channel=list(grouping.reagent_channel),
        separations=[list(s) for s in grouping.separations],
        waived=[list(w) for w in grouping.waived],
        tanks=[
            dict(
                name=t.name,
                acid_allowed=t.acid_allowed,
                notes=list(t.notes),
                stock_litres_per_batch=litres / injection_ratio,
                products=[
                    dict(
                        id=p.product_id,
                        name=p.name,
                        gramsPerLitre=p.grams_per_litre,
                        gramsPerBatch=p.grams_per_litre * litres,
                        stockGramsPerLitre=p.grams_per_litre * injection_ratio,
                        basis=p.basis,
                    )
                    for p in t.products
                ],
            )
            for t in grouping.tanks
        ],
    )
    return tanks, grouping, solubility, available_tanks, capacities


def _assumed_limits(recipe, water, amounts):
    """The stated amounts that excused an incidental nutrient from needing a
    declared maximum, with what the products add and the basis of each.
    """
    water = water or {}
    return [
        dict(
            symbol=row['symbol'],
            product_mg_per_l=row['ppm'] - water.get(row['symbol'], 0.0),
            amount_mg_per_l=record['mgPerL'],
            basis=record['basis'],
        )
        for row, record in excused_rows(recipe['incidentalContributions'], water, amounts)
    ]


def _formulation_record(recipe, litres, water=None, amounts=None):
    """The formulation section: the salts, the target rows and what stayed unmet."""
    sources = {r['symbol']: r.get('source', []) for r in recipe['incidentalContributions']}
    return dict(
        feasible=recipe['feasible'],
        targets_met=all(
            met(r['target'], r['final']) for r in recipe['rows'] if r['target'] is not None
        ),
        match_criterion=dict(
            relative=RELATIVE_TOLERANCE, zero_target_mg_per_l=ZERO_TARGET_TOLERANCE_MG_PER_L
        ),
        salts=[
            dict(
                id=s['id'],
                name=s['name'],
                gramsPerLitre=s['gramsPerLitre'],
                gramsPerBatch=s['gramsPerLitre'] * litres,
            )
            for s in recipe['salts']
        ],
        rows=[
            dict(
                symbol=r['symbol'],
                target=r['target'],
                final=r['final'],
                deltaPct=r['deltaPct'],
                **({} if r['target'] else {'source': sources.get(r['symbol'], [])}),
            )
            for r in recipe['rows']
            if r['target'] is not None or r['final'] > 1e-6
        ],
        unmet=recipe['unmetTargets'],
        incidental_review=[
            r['symbol'] for r in review_rows(recipe['incidentalContributions'], water, amounts)
        ],
        ion_balance=recipe['targetIonBalance'],
        # The ammonium allowance (G23), shown with its basis, and
        # total N as the sum of the three forms (D1, D2).
        ammonium_allowance=recipe.get('ammoniumLimit'),
        total_n=recipe.get('totalN'),
    )


def _assumptions(grouping, temperature_c):
    """The assumptions every report states beside the result."""
    return [
        'Planning calculation, not a dosing instruction: measure EC and pH after mixing.',
        'Product grades are the supplied records; confirm them against supplier certificates.',
        'EC is the experimental speciation estimate (McCleskey 2012), not a measurement.',
        'Tanks follow '
        + grouping.source
        + '; no equipment or small-dose separation waiver is applied. '
        f'Stock limits are compared per litre of solution at {temperature_c:g} '
        '°C (basis and source temperature shown); missing or incomparable limits require review '
        'and no comparison approves a mixed stock.',
        'A positive saturation index is a precipitation risk, not a predicted rate.',
        'Closed carbon: the mixed tank does not exchange CO2 with air.',
        'Chemistry at 25 °C only.',
        'No real-mixture predictive accuracy is claimed: results are calculations checked '
        'against reference models, and any accuracy claim needs measured evidence '
        '(issue #41).',
        'Meeting a nutrient target does not establish that nutrients remain dissolved or '
        'available; the dissolved-target calculation is not supported, so dissolved species '
        'and predicted precipitate are reported apart from the totals.',
        '1 L of solution is taken as 1 kg of water.',
    ]


def _apply_stage_evidence(summary, workflow, stages):
    """Make the stage evidence describe the same final recipe as the visible stage messages."""
    # Stage evidence must describe the same final recipe as the visible
    # stage messages. Keep alternative evaluations and the original
    # workflow evidence unchanged.
    volumetric = workflow.stages.get('volumetric_stocks')
    if volumetric is not None:
        summary['volumetric_stocks'] = deepcopy(volumetric.value)
        if volumetric.status == 'blocked':
            summary['matrix'] = extend(summary['matrix'], _volumetric_findings(volumetric))
            summary['status'] = summary['matrix']['recipe']
    for requirement in summary['remedies'].get('requirements', []):
        kind, _, name = requirement['id'].partition(':')
        if kind == 'stage' and name in stages:
            stage = stages[name]
            requirement['status'] = stage['status']
            requirement['evidence'] = dict(
                error_code=stage['error_code'], message=stage['message']
            )


def _bind_identity(summary, canonical, recipe, state):
    """Bind the summary to the canonical calculation it was drawn from."""
    summary['calculation_identity'] = dict(
        status='bound' if canonical is not None else 'legacy_unverified',
        result_id=canonical.result_id if canonical is not None else None,
        input_sha256=None,
        source_sha256=None,
        recipe_sha256=None,
        state_sha256=None,
    )
    if canonical is not None:
        from .canonical_result import digest

        snapshot = canonical.to_dict()
        # The supplied inputs and product assays are saved with the result
        # and bound by input_sha256 (Q27).
        summary['supplied_inputs'] = snapshot['inputs']
        summary['calculation_identity'].update(
            input_sha256=digest(snapshot['inputs']),
            source_sha256=digest(snapshot['sources']),
            recipe_sha256=digest(recipe),
            state_sha256=digest(state) if state is not None else None,
        )


def _apply_reagent_preparation(summary, volumes):
    """Include reagent capacity before deriving any component statuses."""
    if volumes is not None:
        summary['volumes'] = volumes
        summary['reagent_preparation'] = reagent_preparation(summary)
        preparation = summary['reagent_preparation']
        if preparation and preparation['status'] == 'blocked':
            summary['matrix'] = extend(
                summary['matrix'],
                [
                    finding(
                        'preparation',
                        'does_not_fit',
                        'reagent_preparation_blocked',
                        preparation['message'],
                    )
                ],
            )
            summary['stages']['reagent_preparation'] = dict(
                status='blocked',
                error_code=None,
                message=preparation['message'],
                required_inputs=[],
            )
            summary['warnings'].append('reagent_preparation: ' + preparation['message'])


def _decision_basis(summary):
    """Distinguish strict candidate diagnostics from weighed recipe acceptance."""
    formulation = summary['formulation']
    selected = (summary.get('ph') or {}).get('selected') or {}
    inside = inside_range(summary)
    misses = [row['symbol'] for row in formulation['rows'] if missed_target(row)]
    return dict(
        strict_targets_met=formulation['targets_met'],
        targets_met_with_ranges=all(symbol in inside for symbol in misses),
        accepted_by_range=[symbol for symbol in misses if symbol in inside],
        incidental_allowances=[row['symbol'] for row in summary['assumed_limits']],
        candidate_status=selected.get('status'),
        joint_accepted=(selected.get('joint') or {}).get('accepted'),
    )


def summarize_batch(
    workflow,
    products,
    *,
    title,
    water_label,
    injection_ratio=100,
    rules=(),
    temperature_c=20,
    available_tanks=None,
    tank_capacities_litres=None,
    requested_ec_ms_cm=None,
    incidental_amounts=None,
    stock_volumes=None,
):
    """Plain data for a grower report and batch sheet.

    ``workflow`` is a ``plan_fertilizer_workflow`` result with a final
    volume; ``products`` are the product records it was planned with
    (they give the tank grouping its chemistry); ``rules`` are extra
    ``compatibilityRule`` records. When a pH plan is selected its
    refitted recipe, which counts the reagent's nutrients, is the recipe
    to weigh. Each concentrate is compared with that product's own
    solubility value (catalogue data first, then the historical table),
    per litre of stock solution. Missing or incomparable limits
    require review.

    ``available_tanks`` and ``tank_capacities_litres`` declare the
    equipment (D3). Undeclared, two tanks are assumed and the summary
    says so (``available_tanks_declared`` false). Capacities are listed
    in tank order, one per available tank; a tank that cannot hold its
    stock volume is reported as a preparation that does not fit (the recipe
    is not blocked), and the recipe and equipment are never changed to
    make it fit.
    """
    if requested_ec_ms_cm is not None and (
        isinstance(requested_ec_ms_cm, bool)
        or not isinstance(requested_ec_ms_cm, (int, float))
        or not finite(requested_ec_ms_cm)
        or requested_ec_ms_cm <= 0
    ):
        raise DeliveryError('invalid_value', 'requested_ec_ms_cm must be finite and positive')
    canonical = workflow.canonical_result
    if canonical is not None:
        canonical.verify(workflow, products)
    batch = workflow.stages.get('batch')
    if batch is None or batch.status != 'calculated':
        raise DeliveryError('missing_field', 'the workflow needs a final volume for a batch sheet')
    litres = batch.value.final_volume.value
    stages = {name: _stage(stage) for name, stage in workflow.stages.items()}
    ph_stage = workflow.stages.get('ph_adjustment')
    plan = ph_stage.value if ph_stage is not None else None
    chosen = plan.selected if plan is not None else None
    # Rejected-candidate diagnostics must never replace the weighed
    # recipe state.
    rejected = None
    if plan is not None and chosen is None:
        rejected = next(
            (c for c in plan.candidates if c.target is not None and c.direction == plan.direction),
            None,
        )
    recipe = weighed_recommendation(workflow)
    # Report target misses and incidental contributions from the weighed
    # recipe, once, with the acceptable ranges: the matrix findings and every
    # stage text and status below are written from these two reasons.
    deviation = range_assessment(
        workflow.deviation_ranges,
        {r['symbol']: r['target'] for r in recipe['rows'] if r['target'] is not None},
        {r['symbol']: r['final'] for r in recipe['rows']},
    )
    water_ppm = _water_ppm(workflow)
    missed, unreviewed = _target_reasons(recipe, deviation, water_ppm, incidental_amounts)
    reason = '; '.join(filter(None, (missed, unreviewed))) or None
    review = ('requires_review', reason) if reason else ('calculated', None)
    form = stages['formulation']
    if form['status'] in ('calculated', 'requires_review'):  # preserve blocks
        form['status'], form['message'] = review

    ph = _ph_record(workflow, ph_stage, plan, chosen)
    # The pH stage judges targets strictly; its review restates the recipe's.
    ph_review = stages.get('ph_adjustment')
    if ph_review is not None and ph_review['status'] == 'requires_review':
        ph_review['status'], ph_review['message'] = review
        ph['status'], ph['message'] = review  # a review status means a plan, so ph exists

    state, chemistry, ec = _chemistry_and_ec(workflow, plan, chosen, rejected)

    tanks, grouping, solubility, available_tanks, capacities = _tank_plan(
        recipe,
        products,
        rules,
        injection_ratio,
        temperature_c,
        available_tanks,
        tank_capacities_litres,
        litres,
    )

    warnings = list(recipe['warnings'])
    if ec:
        warnings.extend(ec.get('warnings', ()))
        if ec.get('reason'):
            warnings.append('EC: ' + ec['reason'].replace('_', ' ') + '.')
        note = requested_ec_note(requested_ec_ms_cm, ec)
        if note:
            warnings.append(note)
        warnings.append(ec.get('qualifier', QUALIFIER))
    chemistry_stage = workflow.stages.get('chemistry')
    concentration_basis = (
        chemistry_stage.value.get('concentration_basis')
        if chemistry_stage is not None and isinstance(chemistry_stage.value, dict)
        else None
    )
    if concentration_basis:
        warnings.append(
            'Concentration basis: '
            + concentration_basis['note']
            + ' Uncertainty: '
            + concentration_basis['uncertainty']
            + '.'
        )
    if chemistry_stage is not None and isinstance(chemistry_stage.value, dict):
        warnings.extend(chemistry_stage.value.get('water_input_notes', []))
    for name, stage in stages.items():
        if name in TARGET_FIT_STAGES and stage['status'] == 'requires_review':
            continue  # the matrix lists the reason once
        if stage['status'] in ('blocked', 'requires_review') and stage['message']:
            warnings.append(f'{name}: {stage["message"]}')
    if chemistry:

        def said(text):
            return any(text in w for w in warnings)

        warnings += risk_warnings(chemistry['phase_assessment'])
        warnings += [a for a in chemistry['advisories'] if not said(a)]
    warnings = list(dict.fromkeys(warnings))
    findings = []
    stage_blocked = any(
        workflow.stages[n].status == 'blocked'
        for n in ('formulation', 'chemistry')
        if n in workflow.stages
    )
    if workflow.stages['formulation'].status == 'blocked':
        findings.append(
            finding(
                'target_fit',
                'blocked',
                'declared_maximum_exceeded',
                stages['formulation']['message'] or 'a declared nutrient maximum is exceeded',
            )
        )
    else:
        if missed:
            findings.append(finding('target_fit', 'requires_review', 'target_missed', missed))
        if unreviewed:
            findings.append(
                finding('target_fit', 'requires_review', 'incidental_no_maximum', unreviewed)
            )
    if chemistry_stage is not None and chemistry_stage.status == 'blocked':
        findings.append(
            finding(
                'model_basis',
                'requires_review',
                'chemistry_unavailable',
                stages['chemistry']['message'] or 'the chemistry could not be calculated',
            )
        )
    findings += _ph_findings(ph_stage, plan)
    findings += _stage_review_findings(workflow)
    if chemistry and chemistry['phase_assessment']['risk']:
        phases = ', '.join(item[0] for item in chemistry['phase_assessment']['risk'])
        findings.append(
            finding(
                'chemical_stability',
                'requires_review',
                'precipitation_risk',
                f'precipitation risk: {phases}',
            )
        )
    if ph_stage is not None and ph_stage.error_code in PH_NOT_PLANNED:
        warnings.append(
            f'{ph_stage.message}. pH was not planned: measure it after mixing and adjust before '
            f'use.'
        )
    elif ph_stage is None and not stage_blocked:
        warnings.append('pH was not planned: measure it after mixing and adjust before use.')

    water, limits = _water_and_limits(workflow, recipe)
    # Final acceptance of the recipe to weigh, on the laboratory basis
    # (#84): a hard limit always blocks, and a decision the charge
    # balancing alone would change asks for review; review never
    # downgrades a block.
    for row in limits:
        if row['decision'] == 'exceeds_limit':
            message = (
                f'{row["symbol"]} {row["analyticalPpm"]:.4g} mg/L exceeds the declared '
                f'{row["maximumPpm"]:g} mg/L maximum (laboratory analysis).'
            )
            warnings.append(message)
            findings.append(finding('target_fit', 'blocked', 'declared_maximum_exceeded', message))
        if row['balancingChangesDecision'] and not any(row['note'] in w for w in warnings):
            warnings.append(row['note'])
    # Equipment never blocks the recipe: a tank count, a capacity or a
    # stock that does not dissolve is a preparation finding.
    if len(grouping.tanks) > available_tanks:
        note = extra_tank_note(grouping, available_tanks)
        warnings.append(note)
        findings.append(
            finding(
                'preparation',
                'does_not_fit',
                'too_many_tanks',
                assumed_note(note, tanks['available_tanks_declared']),
            )
        )
    stock_litres = litres / injection_ratio
    for tank, capacity in zip(grouping.tanks, capacities):
        fits = stock_litres <= capacity
        tanks['equipment']['fit'].append(
            dict(
                tank=tank.name,
                stock_litres=stock_litres,
                capacity_litres=capacity,
                fits=fits,
            )
        )
        if not fits:
            message = (
                f'Tank {tank.name} cannot hold {stock_litres:g} L of stock at '
                f'1:{injection_ratio:g}; its declared capacity is {capacity:g} L. The recipe '
                'is unchanged; use a larger tank or a different injection ratio.'
            )
            warnings.append(message)
            findings.append(finding('preparation', 'does_not_fit', 'stock_over_capacity', message))
    warnings.append('Tank separation is a structural assignment, not qualified mixture approval.')
    for note in (
        unverified_temperature_note(solubility, temperature_c),
        unverified_basis_note(solubility),
    ):
        if note:
            warnings.append(note)
            findings.append(finding('preparation', 'not_verified', 'solubility_not_checked', note))
    for row in solubility:
        if row.status == 'exceeds':
            message = exceeds_message(row, temperature_c)
            warnings.append(message)
            findings.append(
                finding('preparation', 'does_not_fit', 'stock_exceeds_solubility', message)
            )
        elif row.status == 'not_comparable':
            if 'saturated solution density' in row.qualification['unverified']:
                message = f'{row.product}: assumed density cannot establish a stock limit.'
                warnings.append(message)
                findings.append(
                    finding('preparation', 'not_verified', 'solubility_not_checked', message)
                )
            if 'water conversion' in row.qualification['unverified']:
                message = (
                    f'{row.product}: g/L water is not comparable to g/L stock solution '
                    'without matching product, temperature and density evidence.'
                )
                warnings.append(message)
                findings.append(
                    finding('preparation', 'not_verified', 'solubility_not_checked', message)
                )
        elif row.status != 'ok':
            message = f'{row.product}: solubility not checked ({row.reason}).'
            warnings.append(message)
            findings.append(
                finding('preparation', 'not_verified', 'solubility_not_checked', message)
            )
    requirement = (deviation or {}).get('requirement')
    if requirement and requirement['status'] != 'met':
        # The final recipe, with the reagent, is judged against the required ranges.
        message = (
            'A required deviation range is not met: '
            + ', '.join(
                f'{u["symbol"]} is {u["position"]} its range by {u["outsideBy"]:.3g} mg/L'
                for u in requirement['unmet']
            )
            + '. No range was widened.'
        )
        warnings.append(message)
        findings.append(finding('target_fit', 'requires_review', 'required_range_unmet', message))
    matrix = assemble(findings)
    status = matrix['recipe']

    summary = dict(
        remedies=deepcopy(workflow.remedies),
        title=title,
        water_label=water_label,
        flahax_version=__version__,
        batch_litres=litres,
        target_ph=workflow.target_ph,
        target_ph_interval=list(workflow.ph_interval) if workflow.ph_interval else None,
        deviation_ranges=deviation,
        status=status,
        matrix=matrix,
        water=water,
        limits=limits,
        formulation=_formulation_record(recipe, litres, water_ppm, incidental_amounts),
        assumed_limits=_assumed_limits(recipe, water_ppm, incidental_amounts),
        ph=ph,
        chemistry=chemistry,
        ec=ec,
        requested_ec=None
        if requested_ec_ms_cm is None
        else dict(
            requested_ms_cm=requested_ec_ms_cm, note=requested_ec_note(requested_ec_ms_cm, ec)
        ),
        tanks=tanks,
        stages=stages,
        warnings=warnings,
        concentration_basis=concentration_basis,
        solubility=[dict(**asdict(r), note=SINGLE_SALT) for r in solubility],
        assumptions=_assumptions(grouping, temperature_c),
    )

    _apply_stage_evidence(summary, workflow, stages)
    _apply_reagent_preparation(summary, stock_volumes)
    summary['matrix']['basis'] = _decision_basis(summary)
    summary['statuses'] = result_statuses(summary)
    summary['status_explanations'] = status_explanations(summary)
    _bind_identity(summary, canonical, recipe, state)
    return seal_summary(summary)
