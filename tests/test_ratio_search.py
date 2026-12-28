# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Strength searches identify the rounded recipe assessed."""

import json
from pathlib import Path
import unittest
from unittest.mock import patch

from flahax import plan_ratio_recipe, search_ratio_recipe
from flahax.aqueous_model import solve
from flahax.planning_request import execute, serializable
from flahax.delivery_contracts import DeliveryError

OPTIONS = dict(
    cation_shares=[50, 30, 20],
    anion_shares=[5, 3, 1],
    ph=6.3,
    volume_litres=10,
    water="demineralized",
    water_mass_kg=10,
    ph_range=[6.28, 6.32],
    mass_decimals=5,
    saturation_margin=0.0,
    selected_phases=["Brushite", "Monetite", "Hydroxyapatite"],
)


class RatioSearchTests(unittest.TestCase):
    def test_default_margin_reduces_strength_and_survives_rounding(self):
        options = {k: v for k, v in OPTIONS.items() if k != "saturation_margin"}
        result = search_ratio_recipe(strength_range=[1, 3], **options)
        self.assertEqual(result["saturation_margin"], 0.3)
        self.assertEqual(result["status"], "found")
        self.assertLess(result["requested_strength_mmol_l"], 1.8)
        check = result["recipe"]["rounded_verification"]
        self.assertEqual(check["status"], "passed")
        self.assertAlmostEqual(check["maximum_activity_product_fraction"], 10**-0.3)
        for row in check["phase_maxima"].values():
            self.assertLess(row["si"], -0.3000001)

        request = dict(options, counted_mmol_l=1.8, saturation_margin=0.3)
        self.assertEqual(execute("ratio", request)["rounded_verification"]["status"], "failed")

    def test_strongest_steiner_candidate(self):
        result = search_ratio_recipe(strength_range=[1, 3], **OPTIONS)
        self.assertEqual(result["status"], "found")
        self.assertGreater(result["requested_strength_mmol_l"], 1.8)
        self.assertLess(result["requested_strength_mmol_l"], 1.95)
        check = result["recipe"]["rounded_verification"]
        self.assertEqual(check["status"], "passed")
        for row in check["phase_maxima"].values():
            self.assertLess(row["si"], check["si_required_below"])
        self.assertEqual(result["limiting_phase"], "Hydroxylapatite")
        self.assertEqual(result["controlling_ph"], 6.32)

        bracket = result["transition_brackets"][-1]
        self.assertLessEqual(bracket["width"], result["strength_tolerance"])
        next_recipe = plan_ratio_recipe(counted_mmol_l=bracket["failing_strength"], **OPTIONS)
        self.assertEqual(next_recipe["rounded_verification"]["status"], "failed")

    def test_cap_and_no_feasible_recipe(self):
        cap = search_ratio_recipe(strength_range=[1, 1.5], scan_points=3, **OPTIONS)
        self.assertTrue(cap["search_cap_reached"])
        self.assertEqual(cap["requested_strength_mmol_l"], 1.5)
        none = search_ratio_recipe(strength_range=[3, 4], scan_points=3, **OPTIONS)
        self.assertEqual(none["status"], "no_feasible_candidate_found")
        self.assertIsNone(none["recipe"])

    def test_invalid_search_parameters(self):
        for changes in (
            {"strength_range": [3, 1]},
            {"strength_range": [0, 3]},
            {"strength_tolerance": 0},
            {"scan_points": True},
            {"scan_points": 2},
            {"ph_range": None},
            {"saturation_margin": -0.1},
            {"saturation_margin": float("nan")},
            {"saturation_margin": True},
        ):
            args = dict(OPTIONS, strength_range=[1, 3])
            args.update(changes)
            with self.subTest(changes=changes), self.assertRaises(DeliveryError):
                search_ratio_recipe(**args)

    def test_incomplete_evaluation_cannot_claim_complete_search(self):
        def evaluate(**options):
            result = plan_ratio_recipe(**options)
            if options["counted_mmol_l"] > 1.4:
                result["rounded_verification"]["status"] = "incomplete"
            return result

        with patch("flahax.ratio_search.plan_ratio_recipe", side_effect=evaluate):
            result = search_ratio_recipe(strength_range=[1, 2], scan_points=3, **OPTIONS)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["recipe"]["rounded_verification"]["status"], "passed")

    def test_cli_adapter_selects_search_and_rejects_two_strength_modes(self):

        payload = dict(OPTIONS, strength_range=[1, 1.5], scan_points=3)
        self.assertTrue(execute("ratio", payload)["search_cap_reached"])
        with self.assertRaises(DeliveryError):
            execute("ratio", dict(payload, counted_mmol_l=1))

    def test_refines_multiple_observed_feasible_regions(self):
        def evaluate(**options):
            strength = options["counted_mmol_l"]
            passed = strength < 1.3 or 2 <= strength < 2.7
            return {
                "rounded_verification": {
                    "status": "passed" if passed else "failed",
                    "phase_maxima": {"Hydroxylapatite": {"si": -0.1, "ph": 6.32}},
                }
            }

        with patch("flahax.ratio_search.plan_ratio_recipe", side_effect=evaluate):
            result = search_ratio_recipe(strength_range=[1, 3], scan_points=5, **OPTIONS)
        self.assertEqual(result["status"], "found")
        self.assertEqual(len(result["transition_brackets"]), 2)
        self.assertAlmostEqual(result["requested_strength_mmol_l"], 2.7, delta=1e-5)
        for bracket in result["transition_brackets"]:
            self.assertLessEqual(bracket["width"], 1e-5)

    def test_activity_model_limit_is_incomplete(self):
        with patch(
            "flahax.ratio_search.plan_ratio_recipe",
            side_effect=DeliveryError("activity_model_out_of_range", "Davies limit"),
        ):
            result = search_ratio_recipe(strength_range=[1, 3], scan_points=3, **OPTIONS)
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["recipe"])

    def test_shipped_cutoff_from_serialized_masses(self):
        path = Path(__file__).resolve().parents[1] / "examples/steiner-ratio-search.json"
        args = json.loads(path.read_text(encoding="utf-8"))
        result = json.loads(json.dumps(serializable(execute("ratio", args)), allow_nan=False))
        self.assertEqual(result["status"], "found")
        self.assertEqual(list(result)[:3], ["status", "requested_strength_mmol_l", "recipe"])
        bracket = result["transition_brackets"][-1]
        self.assertEqual(result["requested_strength_mmol_l"], bracket["passing_strength"])
        fixed = {
            k: v
            for k, v in args.items()
            if k not in ("strength_range", "strength_tolerance", "scan_points")
        }
        adjacent = json.loads(
            json.dumps(
                plan_ratio_recipe(counted_mmol_l=bracket["failing_strength"], **fixed),
                allow_nan=False,
            )
        )
        for recipe, expected in ((result["recipe"], "passed"), (adjacent, "failed")):
            self.assertEqual(recipe["ingredients_basis"], "analytical_design")
            self.assertEqual(recipe["numerical_decision"], "rounded_verification")
            self.assertLess(
                list(recipe).index("rounded_verification"), list(recipe).index("ingredients")
            )
            check = recipe[recipe["numerical_decision"]]
            self.assertEqual(check["status"], expected)
            self.assertEqual(check["mass_decimals"], 5)
            self.assertEqual(check["water_mass_kg"], 10)
            self.assertEqual(check["volume_litres"], 10)
            self.assertEqual(check["temperature_c"], 25)
            self.assertEqual(check["target_ph"], 6.3)
            self.assertEqual(check["si_required_below"], -0.3000001)
            self.assertEqual(check["delivery_basis"], "rounded_grams")
            self.assertIsNone(check["dose_decimals"])
            self.assertEqual(check["ph_range"], [6.28, 6.32])
            self.assertIn(6.32, check["evaluated_ph"])
            self.assertEqual(
                [row["grams"] for row in check["ingredients"]],
                [round(row["grams"], 5) for row in recipe["ingredients"]],
            )
            totals = _steiner_totals(check["ingredients"], check["water_mass_kg"])
            for ion, value in totals.items():
                self.assertAlmostEqual(value, check["aqueous_totals_mol_kg"][ion], places=14)
            strength = (
                sum(totals.values()) * check["water_mass_kg"] * 1000 / check["volume_litres"]
            )
            self.assertAlmostEqual(strength, check["counted_mmol_l"])
            self.assertNotAlmostEqual(strength, recipe["counted_mmol_l"])
            self.assertLessEqual(6.28, check["rounded_ph"])
            self.assertLessEqual(check["rounded_ph"], 6.32)
            self.assertAlmostEqual(solve(totals, check["rounded_ph"]).charge_balance, 0, places=12)
            samples = [solve(totals, ph).saturation_indices for ph in check["evaluated_ph"]]
            maxima = {
                phase: max(sample[phase] for sample in samples)
                for phase in check["selected_phases"]
            }
            for phase, si in maxima.items():
                self.assertAlmostEqual(si, check["phase_maxima"][phase]["si"], places=10)
            self.assertEqual(
                max(maxima.values()) < check["si_required_below"], expected == "passed"
            )

        # Substituting the full-precision design flips the endpoint verdict.
        design = _steiner_totals(result["recipe"]["ingredients"], 10)
        self.assertGreater(solve(design, 6.32).saturation_indices["Hydroxylapatite"], -0.3000001)

    def test_rebuild_cannot_substitute_another_passing_recipe(self):
        first = plan_ratio_recipe(counted_mmol_l=1.2, **OPTIONS)
        other = plan_ratio_recipe(counted_mmol_l=1.3, **OPTIONS)
        with patch("flahax.ratio_search.plan_ratio_recipe", side_effect=[first] * 3 + [other]):
            result = search_ratio_recipe(strength_range=[1, 1.2], scan_points=3, **OPTIONS)
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["recipe"])

    def test_design_only_has_no_delivery_decision(self):
        result = plan_ratio_recipe(
            **dict(OPTIONS, counted_mmol_l=1, ph_range=None, selected_phases=None)
        )
        self.assertIsNone(result["numerical_decision"])
        self.assertEqual(result["ingredients_basis"], "analytical_design")
        self.assertNotIn("rounded_verification", result)


def _steiner_totals(rows, water_kg):
    # Independent stoichiometry including hydrate water and KOH potassium.
    k, ca, mg, h, o, s, n, p = 39.0983, 40.078, 24.305, 1.00784, 15.999, 32.06, 14.0067, 30.973762
    water, nitrate = 2 * h + o, n + 3 * o
    grams = {row["formula"]: row["grams"] for row in rows}
    a = grams["KH2PO4"] / (k + 2 * h + p + 4 * o)
    b = grams["Ca(NO3)2.4H2O"] / (ca + 2 * nitrate + 4 * water)
    c = grams["MgSO4.7H2O"] / (mg + s + 4 * o + 7 * water)
    d = grams["Mg(NO3)2.6H2O"] / (mg + 2 * nitrate + 6 * water)
    e = grams["KNO3"] / (k + nitrate)
    f = grams["KOH"] / (k + o + h)
    moles = {
        "K+": a + e + f,
        "Ca+2": b,
        "Mg+2": c + d,
        "NO3-": 2 * b + 2 * d + e,
        "PO4-3": a,
        "SO4-2": c,
    }
    return {ion: value / water_kg for ion, value in moles.items()}
