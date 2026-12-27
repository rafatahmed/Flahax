# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""pH adjustment planned together with the recipe (#74, #75, #76, #77).

A reagent that corrects pH also supplies nutrients: nitric acid adds
nitrate-N, phosphoric acid P, sulfuric acid S, potassium hydroxide and
carbonates K. Planned one after the other, the recipe already meets
every target and the reagent then overshoots it, so no plan is
acceptable (#74). Here the reagent's nutrients are counted as supply,
like the water's, and the recipe is fitted again until the dose and the
recipe agree. Acids are pH reagents in this mode and are not offered to
the nutrient fit as salts (#76), and a recipe that misses a target is
still given a pH plan (#77). The dose itself is the same equilibrium
solve for acids and bases: the reagent's anion (acid) or cation (base)
is added at the target pH until the solution is electrically neutral
again.
"""

from dataclasses import dataclass, replace
from collections.abc import Callable, Mapping, Sequence

from .aqueous_model import AqueousResult, solve
from .delivery_contracts import DeliveryError
from .engine import PH_REAGENT, load_library, recommend
from .float_sum import float_sum
from .inputs import finite
from .nitrogen import fitted_targets
from .nutrient_acceptance import assessed_limits
from .ph_candidate import (
    PhCandidate,
    REAGENTS,
    _assess_recipe,
    _check_product,
    _positive,
    blend_recipe,
    judge_candidate,
    make_joint_problem as make_joint_problem,
    nutrient_salts,
)
from .product_conversion import component_nutrient_masses
from .requirement_fit import PH_TOLERANCE  # a pH within 1e-4 is met (G25)
from .root_finding import shrink_bracket

# The recipe and its reagent dose agree when they differ by less than
# this fraction.
DOSE_TOLERANCE = 1e-4


def reagent_dose(totals, initial_ph, target_ph, formula, *, phases=(), initial=None):
    """Moles of reagent per kg water that bring an electroneutral
    solution to target_ph.

    Returns (dose_molal, state at target_ph). The reagent is neutral, so
    the solution's residual charge at the new pH must equal its residual
    at the initial pH; the dose adds the reagent's conserved ions (an
    acid's anion, a base's K+ and carbonate) with its protons or
    hydroxide implicit.
    """
    if formula not in REAGENTS:
        raise DeliveryError('unsupported_reagent', 'supported identities: ' + ', '.join(REAGENTS))
    direction, adds, _, _ = REAGENTS[formula]
    initial = initial or solve(totals, initial_ph, phases=phases)
    if target_ph == initial_ph:
        return 0.0, initial
    if (target_ph > initial_ph) != (direction == 'base'):
        needed = 'base' if target_ph > initial_ph else 'acid'
        raise DeliveryError('wrong_reagent_direction', f'target requires {needed}, not {formula}')
    # An acid's added anion lowers the residual charge at the target pH;
    # a base's cation raises it.
    sign = 1.0 if direction == 'acid' else -1.0
    last = [initial]

    def at(dose):
        amended = dict(totals)
        for basis, n in adds.items():
            amended[basis] = amended.get(basis, 0) + n * dose
        last[0] = solve(amended, target_ph, phases=phases, start=last[0])  # warm start, #61
        return last[0]

    def gap(dose):
        return sign * (at(dose).charge_balance - initial.charge_balance)

    target = at(0.0)
    g_low = sign * (target.charge_balance - initial.charge_balance)
    if g_low < -1e-12:
        raise DeliveryError(
            'wrong_reagent_direction',
            f'target requires the opposite reagent to {formula} under this phase policy',
        )
    low, high = 0.0, 1e-6
    for _ in range(32):
        g_high = gap(high)
        if g_high <= 0:
            break
        low, g_low = high, g_high
        high *= 2
    else:
        raise DeliveryError(
            'nonconvergent',
            'reagent demand could not be bracketed (stage dose bracketing, steps 32, '
            f'last dose {high:g}, charge gap {g_high:g})',
            stage='dose bracketing',
            steps=32,
            dose=high,
            residual=g_high,
        )
    # Same final width as 40 bisection steps from [0, high].
    low, high = shrink_bracket(gap, low, g_low, high, g_high, width=high * 2.0**-40)
    dose = (low + high) / 2
    return dose, at(dose)


@dataclass(frozen=True)
class PhAdjustmentPlan:
    """Every pH reagent tried and the selected one; the pH must still be
    measured after mixing.
    """

    target_ph: float
    unadjusted_ph: float
    direction: str
    candidates: tuple
    selected_product_id: str | None
    selection_policy: str
    unadjusted_recommendation: dict | None = None
    post_mix_measurement_required: bool = True
    unadjusted_state: object | None = None
    # The acceptable pH interval (low, high) when one was asked for; target_ph is then the
    # bound the plan aimed at, or the mix's own pH when it was already inside.
    interval: tuple | None = None

    @property
    def selected(self):
        """The selected candidate, or None."""
        return next((c for c in self.candidates if c.product_id == self.selected_product_id), None)


def _ph_value(value, code):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DeliveryError(code, 'target_ph must be finite in [0,14]')
    if not finite(value) or not 0 <= value <= 14:
        raise DeliveryError('out_of_range', 'target_ph must be finite in [0,14]')
    return float(value)


def normalize_target_ph(target_ph):
    """``(point, interval)``: a point target gives ``(value, None)``; an acceptable
    interval ``(low, high)`` gives ``(None, (low, high))`` and a zero-width interval is
    the point. Raises ``DeliveryError`` for anything else.
    """
    if isinstance(target_ph, (tuple, list)):
        if len(target_ph) != 2:
            raise DeliveryError('invalid_value', 'a pH interval is two numbers, (low, high)')
        low, high = (_ph_value(v, 'invalid_value') for v in target_ph)
        if low > high:
            raise DeliveryError('invalid_value', 'a pH interval needs low <= high')
        return (low, None) if low == high else (None, (low, high))
    return _ph_value(target_ph, 'out_of_range'), None


def plan_coupled_ph(
    salts,
    targets,
    water,
    target_ph,
    *,
    products,
    mix: Callable[[dict], AqueousResult],
    water_mass_kg,
    final_volume_litres,
    maximum_reagent_volume_litres,
    preferred_product_id=None,
    phases=(),
    maximum_concentrations=None,
    joint=None,
    correct_mixed_ph=False,
    water_components=None,
    residual_charge=0.0,
):
    """Fit the recipe and its pH reagent together; one candidate per
    offered product.

    mix(recommendation) returns the mixed state (water and products,
    before any reagent) at its calculated pH. Explicit joint
    configuration supplies controls, final solvent mass, reagent solvent
    fractions and mass caps; optional starting points are checked as
    search seeds. water_components supplies the declared final-basis
    water inventory; residual_charge (eq/kg water) is the charge it
    carries uncancelled, the joint problem's reference charge (decision
    G11). Joint mode evaluates every offered reagent unless
    correct_mixed_ph restricts the search to the initial mix's
    correction direction. Each fit independently calculates final pH.
    Legacy mode retains directional fitting, with bounded zero-reagent
    recovery when no matching direction is offered. A candidate's
    quantities and unresolved numerical status remain inspectable.
    """
    point_ph, interval = normalize_target_ph(target_ph)
    mass = _positive(water_mass_kg, 'water_mass_kg')
    volume = _positive(final_volume_litres, 'final_volume_litres')
    cap = _positive(maximum_reagent_volume_litres, 'maximum_reagent_volume_litres')
    if not isinstance(products, (list, tuple)):
        raise DeliveryError('missing_field', 'sourced pH reagent product records are required')
    identifiers = [p.get('id') if isinstance(p, Mapping) else None for p in products]
    if any(not isinstance(i, str) or not i.strip() for i in identifiers) or len(
        set(identifiers)
    ) != len(identifiers):
        raise DeliveryError('invalid_value', 'reagent product IDs must be unique nonempty strings')
    if preferred_product_id is not None and preferred_product_id not in identifiers:
        raise DeliveryError(
            'unknown_product', 'requested reagent product is not in the supplied list'
        )
    if isinstance(phases, (str, bytes)) or not isinstance(phases, Sequence):
        raise DeliveryError('invalid_type', 'phases must be an explicit sequence')
    phases = tuple(phases)
    pool = nutrient_salts(salts)
    unadjusted = recommend(pool, targets, water, maximum_concentrations=maximum_concentrations)
    # Every refit uses the nitrogen rows recommend fitted (D1, G24); the
    # joint search holds the ammonium allowance recommend applied as a
    # declared maximum (G23).
    targets = fitted_targets(targets)
    joint_maxima = assessed_limits(maximum_concentrations, unadjusted)
    base_state = mix(unadjusted)
    if interval is None:
        target_ph = point_ph
    elif interval[0] - PH_TOLERANCE <= base_state.ph <= interval[1] + PH_TOLERANCE:
        # Already acceptable: no reagent. The mix's own pH stands in as the aim.
        target_ph = base_state.ph
    else:
        # The smallest change that qualifies is the nearest bound; never a midpoint.
        target_ph = interval[0] if base_state.ph < interval[0] else interval[1]
    if abs(base_state.ph - target_ph) <= PH_TOLERANCE:
        direction = 'none'
    else:
        direction = 'base' if target_ph > base_state.ph else 'acid'
    candidates = []
    declared_fallbacks = (
        joint.get('sequential_fallbacks', {}) if isinstance(joint, Mapping) else {}
    )
    if not isinstance(declared_fallbacks, Mapping) or not all(
        isinstance(reason, str) and reason for reason in declared_fallbacks.values()
    ):
        raise DeliveryError('invalid_type', 'sequential_fallbacks must map product IDs to reasons')
    fallbacks = declared_fallbacks if correct_mixed_ph else {}
    # First evaluate qualifying joint fits. A sequential alternative is
    # needed only when no usable joint fit exists, or the caller
    # explicitly prefers it.
    ordered = sorted(products, key=lambda p: p['id'] in fallbacks) if fallbacks else products
    for product in ordered:
        identity, formula = product.get('id'), product.get('chemicalFormula')
        zero_failure = None
        try:
            fraction, density = _check_product(product)
            reagent_direction, components, molar_mass, _ = REAGENTS[formula]
            nutrients = component_nutrient_masses(components)
            fallback = fallbacks.get(identity)
            if (
                joint is not None
                and not fallback
                and (not correct_mixed_ph or reagent_direction == direction)
            ):
                from .joint_workflow import joint_candidate

                candidates.append(
                    joint_candidate(
                        pool,
                        targets,
                        water,
                        target_ph,
                        product,
                        unadjusted,
                        mix,
                        mass,
                        volume,
                        cap,
                        phases,
                        joint_maxima,
                        water_components,
                        joint,
                        residual_charge,
                    )
                )
                continue
            if direction == 'none':
                # No reagent, but the same final acceptance as every
                # dosed candidate (#84).
                status, code, message, saturation = judge_candidate(
                    unadjusted, base_state, maximum_concentrations, accepted='not_needed'
                )
                candidates.append(
                    PhCandidate(
                        identity,
                        formula,
                        reagent_direction,
                        status,
                        0.0,
                        0.0,
                        0.0 if density else None,
                        {},
                        unadjusted,
                        base_state,
                        base_state,
                        loss=_loss(unadjusted),
                        error_code=code,
                        message=message,
                        product_record=dict(product),
                        saturation=saturation,
                    )
                )
                continue
            if reagent_direction != direction:
                if (
                    not correct_mixed_ph
                    and water_components is not None
                    and not phases
                    and not any(
                        REAGENTS.get(p.get('chemicalFormula'), ('unknown',))[0] == direction
                        for p in products
                    )
                ):
                    from .joint_workflow import joint_candidate

                    try:
                        candidates.append(
                            joint_candidate(
                                pool,
                                targets,
                                water,
                                target_ph,
                                product,
                                unadjusted,
                                mix,
                                mass,
                                volume,
                                cap,
                                phases,
                                joint_maxima,
                                water_components,
                                residual_charge=residual_charge,
                            )
                        )
                    except DeliveryError as exc:
                        if exc.code not in (
                            'joint_search_incomplete',
                            'joint_verification_failed',
                        ):
                            raise
                        zero_failure = dict(
                            status='search_incomplete',
                            accepted=False,
                            globalOptimalityProven=False,
                            reason=str(exc),
                        )
                    else:
                        continue
                candidates.append(
                    PhCandidate(
                        identity,
                        formula,
                        reagent_direction,
                        'not_applicable',
                        error_code='wrong_reagent_direction',
                        message=f'the feed mixes at pH {base_state.ph:.2f} and must be '
                        f'{"raised" if direction == "base" else "lowered"} to {target_ph:g}',
                        product_record=dict(product),
                        joint_result=zero_failure,
                    )
                )
                continue
            if (
                fallback
                and preferred_product_id is None
                and any(
                    c.status in ('accepted', 'requires_review', 'not_needed')
                    for c in candidates
                    if c.joint_result and c.joint_result.get('status') != 'sequential'
                )
            ):
                candidates.append(
                    PhCandidate(
                        identity,
                        formula,
                        reagent_direction,
                        'not_applicable',
                        message=f'Joint fit verified; skipped sequential fit ({fallback}).',
                        product_record=dict(product),
                    )
                )
                continue
            coupled = _couple(
                pool,
                targets,
                water,
                target_ph,
                product,
                fraction,
                density,
                molar_mass,
                nutrients,
                mix,
                mass,
                volume,
                cap,
                phases,
                maximum_concentrations,
            )
            if fallback:
                if identity in joint.get('solid_reagent_ids', ()):
                    mass_cap = joint['maximum_reagent_mass_g'].get(identity)
                    if mass_cap is not None and coupled.reagent_mass_g > mass_cap:
                        raise DeliveryError(
                            'dose_limit_exceeded', 'solid reagent exceeds the declared mass cap'
                        )
                qualification = f'Sequential pH fit; {fallback}.'
                coupled = replace(
                    coupled,
                    message=' '.join(filter(None, [coupled.message, qualification])),
                    joint_result=dict(
                        status='sequential',
                        reason=qualification,
                        accepted=False,
                        globalOptimalityProven=False,
                    ),
                )
            candidates.append(coupled)
        except DeliveryError as exc:
            candidates.append(
                PhCandidate(
                    identity,
                    formula,
                    REAGENTS.get(formula, ('unknown',))[0],
                    'rejected',
                    error_code=exc.code,
                    message=str(exc),
                    product_record=dict(product) if isinstance(product, Mapping) else None,
                    joint_result=(
                        dict(
                            status={
                                'joint_search_incomplete': 'search_incomplete',
                                'joint_verification_failed': 'verification_failed',
                            }.get(exc.code, 'rejected'),
                            accepted=False,
                            globalOptimalityProven=False,
                            reason=str(exc),
                            **getattr(exc, 'search_counts', {}),
                        )
                        if joint is not None
                        else None
                    ),
                )
            )
    # Accepted plans first; a plan with review-only findings (#78) is
    # usable after review.
    usable = [
        c
        for c in candidates
        if c.status in ('accepted', 'not_needed', 'requires_review')
        and (preferred_product_id is None or c.product_id == preferred_product_id)
    ]
    selected = (
        min(
            usable,
            key=lambda c: (c.status == 'requires_review', c.loss, identifiers.index(c.product_id)),
        ).product_id
        if usable
        else None
    )
    policy = (
        'explicit user choice; no fallback'
        if preferred_product_id is not None
        else 'lowest final nutrient loss; input order breaks ties'
    )
    return PhAdjustmentPlan(
        float(target_ph),
        base_state.ph,
        direction,
        tuple(candidates),
        selected,
        policy,
        unadjusted,
        unadjusted_state=base_state,
        interval=interval,
    )


def _loss(recommendation):
    return float_sum(
        (row['deltaPct'] / 100) ** 2
        for row in recommendation['rows']
        if row['deltaPct'] is not None
    )


def _couple(
    pool,
    targets,
    water,
    target_ph,
    product,
    fraction,
    density,
    molar_mass,
    nutrients,
    mix,
    mass,
    volume,
    cap,
    phases,
    maximum_concentrations,
):
    """Find the reagent dose the recipe fitted for that dose's nutrients
    actually needs.

    F(d) is the dose required by the recipe fitted with supply water +
    reagent(d). A few fixed-point steps settle most feeds; otherwise the
    root of F(d) - d is bracketed (the fixed-point step can oscillate,
    and the recipe can switch products between nearby doses). A
    direction-crossing trial bounds the search but cannot be returned as
    a plan. At a product switch, blend the bracketing product doses and
    solve charge balance on the actual mixture. This preserves
    nonnegative mass accounting; it is not a global joint-optimality
    certificate.
    """
    formula, identity = product['chemicalFormula'], product['id']
    cache = {}

    def contribution(dose):
        return {ion: dose * mass * grams * 1000 / volume for ion, grams in nutrients.items()}

    def evaluate(assumed):
        if assumed not in cache:
            supply = dict(water)
            for ion, mg in contribution(assumed).items():
                supply[ion] = supply.get(ion, 0.0) + mg
            recommendation = recommend(
                pool, targets, supply, maximum_concentrations=maximum_concentrations
            )
            mixed = mix(recommendation)
            try:
                dose, target = reagent_dose(
                    mixed.totals, mixed.ph, target_ph, formula, phases=phases, initial=mixed
                )
            except DeliveryError as exc:
                if exc.code != 'wrong_reagent_direction' or assumed == 0:
                    raise
                # This trial bounds the search but cannot be emitted as
                # a plan.
                dose, target = 0.0, None
            cache[assumed] = (dose, recommendation, mixed, target)
        return cache[assumed]

    def gap(assumed):
        return evaluate(assumed)[0] - assumed

    def settled(assumed):
        dose, _, _, target = evaluate(assumed)
        return target is not None and abs(dose - assumed) <= DOSE_TOLERANCE * max(dose, 1e-12)

    assumed = 0.0
    for _ in range(4):
        if settled(assumed) or evaluate(assumed)[3] is None:
            break
        assumed = evaluate(assumed)[0]
    if not settled(assumed):
        below = [x for x in cache if gap(x) > 0]
        above = [x for x in cache if gap(x) < 0]
        high = min(above) if above else max(cache) * 2 or 1e-6
        for _ in range(30):
            if gap(high) < 0:
                break
            high *= 2
        else:
            raise DeliveryError(
                'nonconvergent', f'{formula} dose could not be bracketed against the recipe'
            )
        low = max([x for x in below if x < high], default=0.0)
        low, high = shrink_bracket(
            gap,
            low,
            gap(low),
            high,
            gap(high),
            relative=DOSE_TOLERANCE,
            accept=lambda x, g_x, lo, hi: settled(x),
            max_steps=60,
        )
        assumed = min(
            (x for x in cache if evaluate(x)[3] is not None),
            key=lambda x: abs(gap(x)) / max(evaluate(x)[0], 1e-12),
        )
    dose, recommendation, mixed, target = evaluate(assumed)
    if not settled(assumed):
        # A product switch makes the optimizer's selection
        # discontinuous. Blend the two bracketing recipes, not their pH
        # values: mass contributions are affine, but chemistry must be
        # solved on each trial mixture.
        ends = [evaluate(x)[1] for x in (low, high)]
        blended = {}

        def at(weight):
            if weight not in blended:
                assumed_dose = low * (1 - weight) + high * weight
                supply = dict(water)
                for ion, mg in contribution(assumed_dose).items():
                    supply[ion] = supply.get(ion, 0.0) + mg
                recipe = blend_recipe(pool, targets, supply, ends, weight, maximum_concentrations)
                state = mix(recipe)
                amended = dict(state.totals)
                for basis, n in REAGENTS[formula][1].items():
                    amended[basis] = amended.get(basis, 0.0) + n * assumed_dose
                target_state = solve(amended, target_ph, phases=phases, start=state)
                blended[weight] = (assumed_dose, recipe, state, target_state)
            return blended[weight]

        def charge_gap(weight):
            _, _, state, target_state = at(weight)
            return target_state.charge_balance - state.charge_balance

        g_left, g_right = charge_gap(0.0), charge_gap(1.0)
        if g_left != 0 and g_right != 0 and (g_left > 0) == (g_right > 0):
            raise DeliveryError('nonconvergent', 'recipe blend does not bracket charge balance')
        left, right = shrink_bracket(charge_gap, 0.0, g_left, 1.0, g_right, width=2.0**-40)
        assumed_dose, recommendation, mixed, _ = at((left + right) / 2)
        dose, target = reagent_dose(
            mixed.totals, mixed.ph, target_ph, formula, phases=phases, initial=mixed
        )
        if abs(dose - assumed_dose) > DOSE_TOLERANCE * max(dose, 1e-12):
            raise DeliveryError('nonconvergent', 'blended recipe and reagent dose disagree')
    # Settling permits a small dose difference; rows and limits must
    # still describe the actual returned dose, for ordinary fits as well
    # as blended recipes.
    supply = dict(water)
    for ion, mg in contribution(dose).items():
        supply[ion] = supply.get(ion, 0.0) + mg
    # An identity reassessment must not drop the search history. Every
    # recommendation carries it (engine.recommend and the joint workflow set it).
    search = recommendation['substitutionSearch']
    recommendation = _assess_recipe(
        pool, targets, supply, recommendation, recommendation['salts'], maximum_concentrations
    )
    recommendation['substitutionSearch'] = dict(
        search, status='candidate_found' if recommendation['feasible'] else 'search_incomplete'
    )
    grams = dose * mass * molar_mass / fraction
    litres = grams / (1000 * density) if density else None
    over_dose = (litres is not None and (litres > cap or litres > volume)) or grams * (
        1 - fraction
    ) > mass * 1000
    status, code, message, saturation = judge_candidate(
        recommendation, target, maximum_concentrations, over_dose
    )
    return PhCandidate(
        identity,
        formula,
        REAGENTS[formula][0],
        status,
        dose,
        grams,
        litres,
        contribution(dose),
        recommendation,
        mixed,
        target,
        len(cache),
        _loss(recommendation),
        code,
        message,
        dict(product),
        saturation,
    )


def catalogue_ph_reagents():
    """Reagent records for the catalogue's sourced pH products (#75),
    ready for plan_coupled_ph.

    The packaged catalogue lists potassium hydroxide, bicarbonate and
    carbonate to raise the pH and phosphoric and nitric acid to lower
    it. A record you supply from your own supplier certificate (assay
    and density) is evaluated beside them.
    """
    records = []
    for salt in load_library()['salts']:
        if salt.get('role') != PH_REAGENT:
            continue
        source = salt.get('source') or {}
        records.append(
            {
                'id': salt['id'],
                'name': salt['name'],
                'chemicalFormula': salt['formula'],
                'massFraction': salt.get('massFraction', 1.0),
                'densityKgPerL': salt.get('densityKgPerL'),
                'physicalForm': salt.get('physicalForm'),
                'solventMassFraction': salt.get('solventMassFraction'),
                'source': source.get('title') or 'FlahaX catalogue',
                'revision': salt['analysisBasis'],
                'recordedAt': source.get('entered') or 'catalogue',
            }
        )
    return records
