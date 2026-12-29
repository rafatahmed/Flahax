# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Conservative, data-driven stock-tank planning for a final FlahaX
recipe.

The planner does not infer chemistry from a product name. Every product
needs a supplied temperature-qualified solubility limit, and any
co-storage ban must come from a versioned compatibility-rule record.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import itertools
from typing import Any, Iterable, Mapping

from .delivery_contracts import (
    DeliveryError,
    validate_compatibility_rule,
    validate_solubility_limit,
)
from .float_sum import float_sum
from .inputs import finite
from .stock_solubility import qualify_single_product
from .delivery_quantities import (
    FinalSolutionRecipe,
    GramsPerLitre,
    InjectionRatio,
    TemperatureCelsius,
    VolumeLitres,
)


@dataclass(frozen=True, slots=True)
class StockTank:
    """A physical tank available for a prepared stock solution."""

    tank_id: str
    capacity: VolumeLitres

    def __post_init__(self) -> None:
        if not isinstance(self.tank_id, str) or not self.tank_id.strip():
            raise DeliveryError("invalid_value", "stock tank id must be a non-empty string")
        if not isinstance(self.capacity, VolumeLitres):
            raise DeliveryError("invalid_type", "stock tank capacity must be a VolumeLitres value")
        object.__setattr__(self, "tank_id", self.tank_id.strip())


@dataclass(frozen=True, slots=True)
class StockSaltDose:
    """One fertilizer's concentration in a stock tank."""

    salt_id: str
    name: str
    concentration: GramsPerLitre


@dataclass(frozen=True, slots=True)
class StockTankPlan:
    """One stock tank: its volume and the fertilizers dissolved in
    it.
    """

    tank: StockTank
    stock_volume: VolumeLitres
    salts: tuple[StockSaltDose, ...]


@dataclass(frozen=True, slots=True)
class StockPlan:
    """A capacity-checked assignment with explicit mixture qualification
    and search status.
    """

    recipe: FinalSolutionRecipe
    injection_ratio: InjectionRatio
    temperature: TemperatureCelsius
    tanks: tuple[StockTankPlan, ...]
    compatibility_rule_ids: tuple[str, ...]
    solubility_limit_ids: tuple[str, ...]
    mixture_approved: bool = False
    status: str = 'requires_review'
    mixture_assessments: tuple[dict, ...] = ()
    assignments_evaluated: int = 0
    search_complete: bool = True
    unverified: tuple[dict, ...] = ()
    # One qualification per product, from the function the batch report also uses.
    qualification: tuple[dict, ...] = ()


def _recorded_limits(limits, product_id):
    """The validated limit records for a product, lowest temperature first."""
    found = [validate_solubility_limit(raw) for raw in limits]
    found = [limit for limit in found if limit['productId'] == product_id]
    return sorted(found, key=lambda limit: (limit['temperatureMinC'], limit['temperatureMaxC']))


def _recorded_ranges(limits, product_id):
    """Temperature ranges of the recorded limits for a product."""
    return [
        [x['temperatureMinC'], x['temperatureMaxC']] for x in _recorded_limits(limits, product_id)
    ]


def _qualify(limits, product_id, temperature_c, selected):
    """Qualify the enforced limit, or the nearest unsupported range."""
    if selected is None:
        recorded = _recorded_limits(limits, product_id)
        if not recorded:
            return qualify_single_product('not_checked', None, temperature_c, None)

        def distance(limit):
            low, high = limit['temperatureMinC'], limit['temperatureMaxC']
            return max(low - temperature_c, temperature_c - high, 0)

        selected = min(recorded, key=distance)
    return qualify_single_product(
        'ok',
        (selected['temperatureMinC'], selected['temperatureMaxC']),
        temperature_c,
        selected.get('basis'),
    )


def _validated_tanks(tanks: Iterable[StockTank]) -> tuple[StockTank, ...]:
    try:
        clean = tuple(tanks)
    except TypeError as exc:
        raise DeliveryError(
            "invalid_type", "tanks must be an iterable of StockTank values"
        ) from exc
    if not clean:
        raise DeliveryError("missing_field", "at least one stock tank is required")
    ids = set()
    for tank in clean:
        if not isinstance(tank, StockTank):
            raise DeliveryError("invalid_type", "tanks must contain StockTank values")
        if tank.tank_id in ids:
            raise DeliveryError("invalid_value", f"stock tanks repeat {tank.tank_id}")
        ids.add(tank.tank_id)
    return tuple(sorted(clean, key=lambda tank: tank.tank_id))


def _limits_at_temperature(
    limits: Iterable[Mapping[str, Any]], temperature: TemperatureCelsius
) -> dict[str, dict]:
    usable: dict[str, dict] = {}
    for raw in limits:
        limit = validate_solubility_limit(raw)
        if limit["temperatureMinC"] <= temperature.value <= limit["temperatureMaxC"]:
            current = usable.get(limit["productId"])
            if current is None or limit["maxGramsPerLitre"] < current["maxGramsPerLitre"]:
                usable[limit["productId"]] = limit
    return usable


def _separated_pairs(ids: list[str], rules: tuple[dict, ...]) -> list[list[int]]:
    """For each product, the earlier products that may not share its
    tank.

    A "separate" rule that lists several products means no two of them
    may be co-stored in the same concentrated tank.
    """
    banned = [set(rule["productIds"]) for rule in rules]
    return [
        [
            earlier
            for earlier in range(index)
            if ids[earlier] != ids[index]
            and any(ids[earlier] in group and ids[index] in group for group in banned)
        ]
        for index in range(len(ids))
    ]


def _assignments(separated, count, steps, step_limit):
    """Yield, in lexicographic order, each placement of the products into
    ``count`` tanks that uses every tank and keeps the separations.

    A product's placement is dropped, with everything below it, as soon
    as it breaks a separation or leaves too few products for the unused
    tanks. ``steps`` counts placements across calls; past
    ``step_limit`` the search stops and the last value is None.
    """
    size = len(separated)
    chosen = [-1] * size
    held = [0] * count
    unused = count
    index = 0
    while index >= 0:
        tank = chosen[index]
        if tank >= 0:
            held[tank] -= 1
            unused += not held[tank]
        tank += 1
        if tank == count:
            chosen[index] = -1
            index -= 1
            continue
        if next(steps) > step_limit:
            break
        chosen[index] = tank
        unused -= not held[tank]
        held[tank] += 1
        if unused >= size - index or any(chosen[other] == tank for other in separated[index]):
            continue
        if index == size - 1:
            yield tuple(chosen)
        else:
            index += 1
    if index >= 0:
        yield None  # stopped at the step limit


def _assess_mixture(tank, temperature, model):
    """Validate caller model evidence against this exact stock and its
    domain.
    """
    if model is None:
        return dict(status='not_supported', reason='no qualified mixture model')
    raw = model(tank, temperature)
    if not isinstance(raw, Mapping):
        raise DeliveryError('invalid_mixture_result', 'mixture model must return a mapping')
    result = dict(raw)
    if result.get('status') not in ('compatible', 'incompatible', 'not_supported'):
        raise DeliveryError('invalid_mixture_result', 'unknown mixture model status')
    if result['status'] != 'compatible':
        return result
    required = ('model_id', 'source', 'revision', 'review_id')
    if result.get('reviewed') is not True or any(
        not isinstance(result.get(k), str) or not result[k].strip() for k in required
    ):
        return dict(status='not_supported', reason='unreviewed mixture model')
    ids = result.get('product_ids')
    if not isinstance(ids, (tuple, list)) or sorted(ids) != sorted(s.salt_id for s in tank.salts):
        return dict(status='not_supported', reason='product or grade identity mismatch')
    if result.get('evaluated_concentrations_g_per_l') != {
        s.salt_id: s.concentration.value for s in tank.salts
    }:
        return dict(status='not_supported', reason='mixture input concentrations do not match')
    if result.get('basis') != 'g_per_l_stock_solution':
        return dict(status='not_supported', reason='unsupported mixture concentration basis')
    keys = (
        'temperature_min_c',
        'temperature_max_c',
        'ionic_strength',
        'ionic_strength_max',
        'total_concentration_max_g_per_l',
    )
    if any(
        isinstance(result.get(k), bool)
        or not isinstance(result.get(k), (int, float))
        or not finite(result[k])
        for k in keys
    ):
        raise DeliveryError('invalid_mixture_result', 'model bounds must be finite numbers')
    if not (
        result['temperature_min_c'] <= temperature.value <= result['temperature_max_c']
        and 0 <= result['ionic_strength'] <= result['ionic_strength_max']
        and float_sum(s.concentration.value for s in tank.salts)
        <= result['total_concentration_max_g_per_l']
    ):
        return dict(
            status='not_supported',
            reason='stock outside reviewed model domain',
            model_id=result['model_id'],
        )
    if result.get('mass_balance_verified') is not True:
        return dict(status='not_supported', reason='mixture mass balance not verified')
    return result


def plan_stocks(
    recipe: FinalSolutionRecipe,
    injection_ratio: InjectionRatio,
    tanks: Iterable[StockTank],
    compatibility_rules: Iterable[Mapping[str, Any]],
    solubility_limits: Iterable[Mapping[str, Any]],
    temperature: TemperatureCelsius,
    *,
    mixture_model=None,
    max_assignments=100000,
) -> StockPlan:
    """Assign a feasible recipe to compatible concentrated-stock tanks.

    Stock concentration is ``final_g_per_litre * injection_ratio`` and
    each used tank holds ``final_volume / injection_ratio``. The planner
    chooses the first qualified assignment using the fewest tanks, then
    tank-id order. Only assignments that keep the separations are
    evaluated; ``max_assignments`` bounds how many, and bounds the
    placements tried to that number times the product count. Without a
    reviewed mixture model, return a structural requires_review plan,
    never mixing approval. The callable receives (StockTankPlan,
    temperature) and must report matched product IDs, basis, source,
    review and domain bounds. Search evaluates alternatives after
    mixture rejection; exhaustion is explicit.
    """
    if not isinstance(recipe, FinalSolutionRecipe):
        raise DeliveryError("invalid_type", "recipe must be a FinalSolutionRecipe value")
    if not recipe.feasible:
        raise DeliveryError(
            "infeasible_recipe", "an infeasible nutrient recipe cannot produce a stock plan"
        )
    if not isinstance(injection_ratio, InjectionRatio):
        raise DeliveryError("invalid_type", "injection_ratio must be an InjectionRatio value")
    if not isinstance(temperature, TemperatureCelsius):
        raise DeliveryError("invalid_type", "temperature must be a TemperatureCelsius value")
    if mixture_model is not None and not callable(mixture_model):
        raise DeliveryError('invalid_type', 'mixture_model must be callable')
    if type(max_assignments) is not int or max_assignments < 1:
        raise DeliveryError('invalid_value', 'max_assignments must be a positive integer')
    clean_tanks = _validated_tanks(tanks)
    rules = tuple(validate_compatibility_rule(item) for item in compatibility_rules)
    solubility_limits = tuple(solubility_limits)
    limits = _limits_at_temperature(solubility_limits, temperature)
    stock_volume = VolumeLitres(recipe.final_volume.value / injection_ratio.value)

    prepared = []
    unverified = []
    qualification = []
    for salt in recipe.salts:
        limit = limits.get(salt.salt_id)
        evidence = _qualify(solubility_limits, salt.salt_id, temperature.value, limit)
        qualification.append(dict(salt_id=salt.salt_id, **evidence))
        concentration = GramsPerLitre(salt.dose.value * injection_ratio.value)
        if limit is None:
            # The evidence does not cover this temperature: keep the quantity,
            # say what is unverified, and approve nothing on it.
            unverified.append(
                dict(
                    salt_id=salt.salt_id,
                    aspect='solubility_limit',
                    requested_temperature_c=temperature.value,
                    recorded_ranges_c=_recorded_ranges(solubility_limits, salt.salt_id),
                )
            )
            prepared.append((salt, concentration, None))
            continue
        if concentration.value > limit["maxGramsPerLitre"]:
            raise DeliveryError(
                "solubility_exceeded",
                f"{salt.salt_id} needs {concentration.value:g} g/L stock, above its "
                f"{limit['maxGramsPerLitre']:g} g/L limit",
            )
        if not evidence['verified']:
            unverified.append(
                dict(salt_id=salt.salt_id, aspect='concentration_basis', limit_id=limit['id'])
            )
        prepared.append((salt, concentration, limit["id"]))

    usable_tanks = tuple(tank for tank in clean_tanks if tank.capacity.value >= stock_volume.value)
    if not usable_tanks:
        raise DeliveryError(
            "capacity_exceeded",
            f"every tank is smaller than the required {stock_volume.value:g} L stock volume",
        )
    if not prepared:
        return StockPlan(
            recipe, injection_ratio, temperature, (), tuple(rule["id"] for rule in rules), ()
        )
    qualification = tuple(qualification)
    unverified = tuple(unverified)

    fallback = None
    evaluated = 0
    separated = _separated_pairs([salt.salt_id for salt, _, _ in prepared], rules)
    # Dead ends spend placements without reaching a candidate, so they are
    # bounded too: as many as ``max_assignments`` whole assignments hold.
    steps, step_limit = itertools.count(1), max_assignments * len(prepared)
    for count in range(1, min(len(usable_tanks), len(prepared)) + 1):
        for assignment in _assignments(separated, count, steps, step_limit):
            if assignment is None or evaluated == max_assignments:
                if fallback is not None:
                    return replace(
                        fallback, search_complete=False, assignments_evaluated=evaluated
                    )
                raise DeliveryError('stock_search_limit', 'assignment search budget exhausted')
            evaluated += 1
            groups = [[] for _ in range(count)]
            for index, tank_index in enumerate(assignment):
                groups[tank_index].append(prepared[index])
            built = tuple(
                StockTankPlan(
                    usable_tanks[i],
                    stock_volume,
                    tuple(StockSaltDose(s.salt_id, s.name, c) for s, c, _ in g),
                )
                for i, g in enumerate(groups)
            )
            assessments = tuple(_assess_mixture(t, temperature, mixture_model) for t in built)
            approved = not unverified and all(a['status'] == 'compatible' for a in assessments)
            candidate = StockPlan(
                recipe,
                injection_ratio,
                temperature,
                built,
                tuple(r['id'] for r in rules),
                tuple(limit_id for g in groups for _, _, limit_id in g if limit_id is not None),
                approved,
                'qualified' if approved else 'requires_review',
                assessments,
                evaluated,
                True,
                unverified,
                qualification,
            )
            if approved:
                return candidate
            if not any(a['status'] == 'incompatible' for a in assessments) and fallback is None:
                fallback = candidate
            if mixture_model is None:
                return candidate  # alternatives cannot create missing model evidence
    if fallback is not None:
        return replace(fallback, assignments_evaluated=evaluated)
    raise DeliveryError(
        'no_stock_assignment',
        'no assignment satisfies the supplied equipment, separations and model',
    )
