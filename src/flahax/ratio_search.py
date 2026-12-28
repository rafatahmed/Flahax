# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Bounded search for numerically passing recipes with optional record
gating.
"""

import math

from .delivery_contracts import DeliveryError
from .inputs import number
from .progress import report
from .ratio_recipe import RATIO_INPUT, _numerical_decision, plan_ratio_recipe
from .steiner_context import historical_context
from .ratio_search_evidence import constraint_violations, observed_limit


def _delivery_identity(recipe):
    # Compare the sampled mixture and policy, excluding solver diagnostics
    # such as charge residuals from an independently initialized solve.
    check = recipe["rounded_verification"]
    fields = (
        "delivery_basis",
        "ingredients",
        "mass_decimals",
        "dose_decimals",
        "counted_mmol_l",
        "volume_litres",
        "water_mass_kg",
        "temperature_c",
        "aqueous_totals_mol_kg",
        "reference_charge_mol_kg",
        "target_ph",
        "ph_range",
        "selected_phases",
        "evaluated_ph",
        "si_required_below",
        "rounding_relative_tolerance",
    )
    return (
        tuple(check.get(field) for field in fields),
        recipe.get("stock_delivery"),
        recipe.get("uncertainty_verification"),
    )


def search_ratio_recipe(
    *,
    strength_range,
    strength_tolerance=1e-5,
    scan_points=33,
    saturation_margin=0.3,
    **recipe_options,
):
    """Scan strength and refine every observed passing-to-failing
    transition.

    Rounded doses can create discontinuities. Report search coverage and
    the strongest verified candidate found, with no global optimality
    assertion.
    """
    if not isinstance(strength_range, (list, tuple)) or len(strength_range) != 2:
        raise DeliveryError("invalid_strength_range", "strength_range requires two values")
    low, high = [
        number(v, "strength_range", positive=True, code=RATIO_INPUT) for v in strength_range
    ]
    if low >= high:
        raise DeliveryError("invalid_strength_range", "Strength bounds must be increasing")
    tolerance = number(strength_tolerance, "strength_tolerance", positive=True, code=RATIO_INPUT)
    if type(scan_points) is not int or not 3 <= scan_points <= 1001:
        raise DeliveryError("invalid_scan_points", "scan_points must be an integer from 3 to 1001")
    if recipe_options.get("ph_range") is None:
        raise DeliveryError("missing_ph_range", "A strength search requires ph_range")
    if "counted_mmol_l" in recipe_options:
        raise DeliveryError("duplicate_strength", "Choose a fixed strength or a search range")
    saturation_margin = number(
        saturation_margin, "saturation_margin", minimum=0.0, code=RATIO_INPUT
    )
    recipe_options["saturation_margin"] = saturation_margin
    required_records = {
        field: flag
        for option, field, flag in (
            ("stock_evidence", "stock_verification", "verified"),
            ("batch_stability", "stability_assessment", "stable"),
        )
        if recipe_options.get(option) is not None
    }
    evaluated = {}
    best = None

    def evaluate(strength):
        nonlocal best
        if strength in evaluated:
            return evaluated[strength]["status"]
        try:
            recipe = plan_ratio_recipe(counted_mmol_l=strength, **recipe_options)
        except DeliveryError as exc:
            if exc.code not in (
                "ratio_infeasible",
                "ratio_allocation_infeasible",
                "ratio_water_exceeds_target",
                "ratio_product_fit_failed",
                "ratio_limit_exceeded",
                "ratio_stock_dose_infeasible",
                "ratio_stock_volume_infeasible",
                "ratio_stock_carrier_infeasible",
                "nonconvergent",
                "activity_model_out_of_range",
            ):
                raise
            status = "failed" if exc.code.startswith("ratio_") else "incomplete"
            evaluated[strength] = {
                "status": status,
                "error": str(exc),
                "error_code": exc.code,
                "constraint_violations": [],
            }
            return status
        check = recipe[_numerical_decision(recipe)]
        status = check["status"]
        if recipe_options.get("stock_evidence") is not None and not recipe.get("verified", False):
            if status == "passed":
                status = "failed"
        if recipe_options.get("batch_stability") is not None and not recipe.get("stable", False):
            if status == "passed":
                status = "failed"
        evaluated[strength] = {
            "status": status,
            "constraint_violations": constraint_violations(recipe, required_records),
        }
        if "stability_assessment" in recipe:
            evaluated[strength]["stability_status"] = recipe["stability_assessment"]["status"]
        if "stock_verification" in recipe:
            evaluated[strength]["verification_status"] = recipe["stock_verification"]["status"]
            evaluated[strength]["evidence_failures"] = recipe["stock_verification"]["failures"]
        if "uncertainty_verification" in recipe:
            evaluated[strength]["failed_checks"] = check["failed_checks"]
        if status == "passed" and (best is None or strength > best[0]):
            best = (strength, recipe)
        return status

    grid = [
        low,
        *(low + (high - low) * i / (scan_points - 1) for i in range(1, scan_points - 1)),
        high,
    ]
    for index, strength in enumerate(grid, 1):
        report('scanning strength', index, len(grid))
        evaluate(strength)
    brackets = []
    for left, right in zip(grid, grid[1:]):
        if evaluated[left]["status"] != "passed" or evaluated[right]["status"] != "failed":
            continue
        for step in range(80):
            if right - left <= tolerance:
                break
            middle = (left + right) / 2
            if not left < middle < right:
                break
            report('narrowing the strength limit, step', step + 1)
            status = evaluate(middle)
            if status == "incomplete":
                break
            if status == "passed":
                left = middle
            else:
                right = middle
        brackets.append(
            {"passing_strength": left, "failing_strength": right, "width": right - left}
        )
    incomplete = any(row["status"] == "incomplete" for row in evaluated.values()) or any(
        bracket["width"] > tolerance for bracket in brackets
    )
    result = {
        "status": "incomplete"
        if incomplete
        else ("found" if best is not None else "no_feasible_candidate_found"),
        "requested_strength_mmol_l": None,
        "recipe": None,
        "strength_range": [low, high],
        "strength_tolerance": tolerance,
        "saturation_margin": saturation_margin,
        "uncertainty": recipe_options.get("uncertainty"),
        "stock_dosing": recipe_options.get("stock_dosing"),
        "initial_scan_points": scan_points,
        "evaluation_count": len(evaluated),
        "evaluations": [{"strength_mmol_l": x, **row} for x, row in sorted(evaluated.items())],
        "transition_brackets": brackets,
        "search_cap_reached": False,
        "verified": False,
        "stable": False,
        "verification_status": "unverified",
        "limiting_phase": None,
        "controlling_ph": None,
        "highest_si_phase": None,
        "highest_si_ph": None,
        "observed_strength_limit": {
            "status": "unknown",
            "reason": "no_selected_candidate",
            "violations": [],
        },
        "limiting_phase_scope": (
            "Compatibility alias for highest_si_phase; "
            "not necessarily the observed strength constraint."
        ),
        "claim": "Strongest numerically passing rounded candidate found over the stated scan and "
        "transition refinements. Disconnected narrow feasible regions may be missed.",
        "coverage": "Every candidate uses the reported pH grid. Rounding can make "
        "feasibility discontinuous. Strength tolerance applies to refined brackets.",
        "historical_context": historical_context(
            strength_range=[low, high],
            ph_range=recipe_options["ph_range"],
            cation_shares=recipe_options["cation_shares"],
            anion_shares=recipe_options["anion_shares"],
        ),
    }
    if recipe_options.get("products") is not None:
        result["limiting_phase_scope"] = (
            "The selected mineral with the highest SI, not necessarily the constraint "
            "controlling strength; product allocation, Na/Cl or solvent limits can control."
        )
        result["allocation_scope"] = (
            "Commercial-product allocation is a local numerical fit. A failed fit "
            "does not prove that no allocation exists; feasible alternatives may be missed."
        )
    if best is None:
        return result
    strength, selected = best
    # Reconstruct again so a cached verdict is not the delivery
    # evidence.
    report('rebuilding the strongest recipe')
    recipe = plan_ratio_recipe(counted_mmol_l=strength, **recipe_options)
    if recipe[_numerical_decision(recipe)]["status"] != "passed":
        result["status"] = "incomplete"
        return result
    if recipe_options.get("stock_evidence") is not None and not recipe.get("verified", False):
        result["status"] = "incomplete"
        return result
    if recipe_options.get("batch_stability") is not None and not recipe.get("stable", False):
        result["status"] = "incomplete"
        return result
    if _delivery_identity(recipe) != _delivery_identity(selected):
        result["status"] = "incomplete"
        return result
    result["stable"] = recipe.get("stable", False)
    result["verified"] = recipe.get("verified", False)
    result["verification_status"] = "verified" if result["verified"] else "unverified"
    maxima = recipe[_numerical_decision(recipe)]["phase_maxima"]
    phase = max(maxima, key=lambda name: maxima[name]["si"])
    result.update(
        requested_strength_mmol_l=strength,
        recipe=recipe,
        search_cap_reached=math.isclose(strength, high, rel_tol=0, abs_tol=0),
        limiting_phase=phase,
        controlling_ph=maxima[phase]["ph"],
        highest_si_phase=phase,
        highest_si_ph=maxima[phase]["ph"],
        observed_strength_limit=observed_limit(strength, high, brackets, evaluated),
    )
    return result
