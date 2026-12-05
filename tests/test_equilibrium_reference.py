# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The equilibrium functions against mass-action laws and mass balances
written out here with literal constants (#501). Nothing is rebuilt from
the constants of the module under test.
"""

import math
import unittest

from flahax import ChMicroProductDose, FertilizerTotals
from flahax.acid_selection import ACIDS
from flahax.ammonia import ammonia_speciation
from flahax.delivery_contracts import DeliveryError
from flahax.equilibrium import davies_gamma, solve_gypsum_equilibrium
from flahax.fertilizer_equilibrium import (
    _phase_limit,
    _phosphate_complexes,
    _remove_for_phase,
    plan_legacy_phreeqc_nitric,
)
from flahax.ph_adjustment import REAGENTS
from flahax.phosphate import orthophosphate_speciation
from flahax.phosphate_complexes import (
    calcium_magnesium_phosphate_speciation,
    hydroxyapatite_hpo4_activity_at_equilibrium,
)
from flahax.struvite_mixture import (
    solve_charge_balanced_struvite_mixture,
    struvite_mixture_speciation,
)

# 25 degC formation constants (log10) as published in PHREEQC's databases.
HPO4, H2PO4, H3PO4 = 12.346, 19.553, 21.721
CA_PO4, CA_HPO4, CA_H2PO4 = 6.459, 2.739, 1.408
MG_PO4, MG_HPO4, MG_H2PO4 = 6.589, 2.870, 1.513
NA_HPO4 = 0.290


def davies(charge, ionic_strength):
    root = math.sqrt(ionic_strength)
    return 10.0 ** (-0.509 * charge**2 * (root / (1 + root) - 0.3 * ionic_strength))


def phosphate_total(free, ph, ionic_strength, sodium=0.0, calcium=0.0, magnesium=0.0):
    """Total phosphate that goes with a free PO4-3 molality and free metals."""
    g1, g2, g3 = (davies(z, ionic_strength) for z in (1, 2, 3))
    po4, ca, mg = free * g3, calcium * g2, magnesium * g2
    hpo4 = 10**HPO4 * po4 * 10**-ph
    h2po4 = 10**H2PO4 * po4 * 10 ** (-2 * ph)
    h3po4 = 10**H3PO4 * po4 * 10 ** (-3 * ph)
    return (
        free
        + hpo4 / g2
        + h2po4 / g1
        + h3po4
        + 10**CA_PO4 * ca * po4 / g1
        + 10**CA_HPO4 * ca * hpo4
        + 10**CA_H2PO4 * ca * h2po4 / g1
        + 10**MG_PO4 * mg * po4 / g1
        + 10**MG_HPO4 * mg * hpo4
        + 10**MG_H2PO4 * mg * h2po4 / g1
        + 10**NA_HPO4 * sodium * g1 * hpo4 / g1
    )


def metal_total(free_metal, free_po4, ph, ionic_strength, logs):
    """Total calcium or magnesium that goes with the free metal and PO4-3."""
    g1, g2, g3 = (davies(z, ionic_strength) for z in (1, 2, 3))
    metal, po4 = free_metal * g2, free_po4 * g3
    hpo4 = 10**HPO4 * po4 * 10**-ph
    h2po4 = 10**H2PO4 * po4 * 10 ** (-2 * ph)
    with_po4, with_hpo4, with_h2po4 = logs
    return free_metal + metal * (
        10**with_po4 * po4 / g1 + 10**with_hpo4 * hpo4 + 10**with_h2po4 * h2po4 / g1
    )


class AqueousLawTests(unittest.TestCase):
    def close(self, value, expected, rel=1e-9):
        self.assertTrue(math.isclose(value, expected, rel_tol=rel), (value, expected))

    def test_davies_coefficient(self):
        self.close(davies_gamma(2, 0.1), davies(2, 0.1), 1e-12)
        self.assertAlmostEqual(davies_gamma(2, 0.1), 0.373185, places=6)

    def test_orthophosphate_follows_mass_action_and_conserves_phosphate(self):
        for ph in (3.0, 6.0, 9.0):
            with self.subTest(ph=ph):
                s = orthophosphate_speciation(0.002, ph, 0.05)
                self.close(s.hpo4_activity / s.po4_activity, 10 ** (HPO4 - ph))
                self.close(s.h2po4_activity / s.po4_activity, 10 ** (H2PO4 - 2 * ph))
                self.close(s.h3po4_activity / s.po4_activity, 10 ** (H3PO4 - 3 * ph))
                self.close(s.po4_molal * davies(3, 0.05), s.po4_activity)
                self.close(s.hpo4_molal * davies(2, 0.05), s.hpo4_activity)
                self.close(s.h2po4_molal * davies(1, 0.05), s.h2po4_activity)
                self.close(s.h3po4_molal, s.h3po4_activity)
                self.close(s.po4_molal + s.hpo4_molal + s.h2po4_molal + s.h3po4_molal, 0.002)

    def test_ammonia_follows_mass_action_and_conserves_nitrogen(self):
        for ph in (6.0, 8.0, 10.0):
            with self.subTest(ph=ph):
                s = ammonia_speciation(0.001, ph, 0.05)
                self.close(s.ammonia_molal / s.ammonium_activity, 10 ** (ph - 9.252))
                self.close(s.ammonium_molal * davies(1, 0.05), s.ammonium_activity)
                self.close(s.ammonium_molal + s.ammonia_molal, 0.001)

    def test_ammonia_ionic_strength_domain_ends_at_0_1(self):
        ammonia_speciation(0.001, 7.0, 0.1)
        with self.assertRaises(DeliveryError) as caught:
            ammonia_speciation(0.001, 7.0, 0.1001)
        self.assertEqual(caught.exception.code, 'out_of_range')

    def test_gypsum_equilibrium_keeps_the_calcium_sulfate_pair(self):
        s = solve_gypsum_equilibrium()
        activity = davies(2, s.ionic_strength) * s.free_calcium_molal
        self.close(s.calcium_sulfate_molal, 10**2.14 * activity**2)
        self.close(s.total_calcium_molal, s.free_calcium_molal + s.calcium_sulfate_molal)
        self.assertAlmostEqual(s.si_gypsum, 0.0, places=8)
        self.assertAlmostEqual(math.log10(activity**2), -4.58, places=8)


class PhosphateComplexTests(unittest.TestCase):
    def close(self, value, expected, rel=1e-8):
        self.assertTrue(math.isclose(value, expected, rel_tol=rel), (value, expected))

    def test_hydroxyapatite_boundary_satisfies_its_reaction(self):
        for calcium, ph in ((0.002, 6.0), (0.0005, 7.5)):
            hpo4 = hydroxyapatite_hpo4_activity_at_equilibrium(calcium, ph)
            self.assertAlmostEqual(
                5 * math.log10(calcium) + 3 * math.log10(hpo4) + 4 * ph, -3.421, places=10
            )

    def test_fixed_ph_complexes_conserve_every_total(self):
        for ph in (3.0, 6.0, 9.0):
            with self.subTest(ph=ph):
                s = calcium_magnesium_phosphate_speciation(0.002, 0.003, 0.001, 0.02, ph, 0.05)
                ca, mg, po4 = s.free_calcium_molal, s.free_magnesium_molal, s.free_phosphate_molal
                self.close(metal_total(ca, po4, ph, 0.05, (CA_PO4, CA_HPO4, CA_H2PO4)), 0.002)
                self.close(metal_total(mg, po4, ph, 0.05, (MG_PO4, MG_HPO4, MG_H2PO4)), 0.003)
                self.close(phosphate_total(po4, ph, 0.05, 0.02, ca, mg), 0.001)

    def test_fertilizer_complexes_conserve_every_total(self):
        gammas = tuple(davies(z, 0.05) for z in (1, 2, 3))
        for ph in (3.0, 6.0, 9.0):
            with self.subTest(ph=ph):
                s = _phosphate_complexes(0.002, 0.003, 0.001, 0.02, ph, *gammas)
                ca, mg, po4 = s['ca'], s['mg'], s['po4']
                self.close(metal_total(ca, po4, ph, 0.05, (CA_PO4, CA_HPO4, CA_H2PO4)), 0.002)
                self.close(metal_total(mg, po4, ph, 0.05, (MG_PO4, MG_HPO4, MG_H2PO4)), 0.003)
                self.close(phosphate_total(po4, ph, 0.05, 0.02, ca, mg), 0.001)

    def test_hydroxyapatite_removes_five_calcium_for_three_phosphate(self):
        totals = FertilizerTotals(calcium=0.02, phosphate=0.009)
        left = _remove_for_phase(totals, 'Hydroxyapatite', 0.001)
        self.assertAlmostEqual(left.calcium, 0.015, places=12)
        self.assertAlmostEqual(left.phosphate, 0.006, places=12)
        self.assertAlmostEqual(_phase_limit(totals, 'Hydroxyapatite'), 0.003, places=12)
        self.assertAlmostEqual(
            _phase_limit(FertilizerTotals(calcium=0.01, phosphate=0.009), 'Hydroxyapatite'),
            0.002,
            places=12,
        )


def net_charge(result):
    """Net charge over every species of the reduced model, with each total
    conserved: sodium held in NaHPO4- is not also free Na+.
    """
    s, ionic_strength, ph = result.species, result.ionic_strength, result.ph
    g1, g2, g3 = (davies(z, ionic_strength) for z in (1, 2, 3))
    po4 = s['PO4-3'] * g3
    hpo4 = 10**HPO4 * po4 * 10**-ph
    h2po4 = 10**H2PO4 * po4 * 10 ** (-2 * ph)
    ca, mg = s['Ca+2'] * g2, s['Mg+2'] * g2
    ca_po4, mg_po4 = 10**CA_PO4 * ca * po4 / g1, 10**MG_PO4 * mg * po4 / g1
    ca_h2po4, mg_h2po4 = 10**CA_H2PO4 * ca * h2po4 / g1, 10**MG_H2PO4 * mg * h2po4 / g1
    na_hpo4 = 10**NA_HPO4 * result.totals.sodium * g1 * hpo4 / g1
    cations = (
        2 * s['Ca+2']
        + 2 * s['Mg+2']
        + s['NH4+']
        + s['K+']
        + (result.totals.sodium - na_hpo4)
        + 10**-ph / g1
        + ca_h2po4
        + mg_h2po4
    )
    anions = (
        3 * s['PO4-3']
        + 2 * s['HPO4-2']
        + s['H2PO4-']
        + 2 * s['SO4-2']
        + s['NO3-']
        + s['Cl-']
        + 2 * s['CO3-2']
        + s['HCO3-']
        + 10 ** (ph - 14) / g1
        + ca_po4
        + mg_po4
        + na_hpo4
    )
    return cations - anions


class LegacyNitricDoseTests(unittest.TestCase):
    def test_the_dose_keeps_the_solution_electroneutral(self):
        """The nitrate that nitric acid adds balances the change in net
        charge over every species between the two pH values.
        """
        solution = dict(
            calcium=0.001,
            magnesium=0.001,
            phosphate=0.001,
            carbonate=0.0024,
            sulfate=0.001,
            nitrate=0.003,
            potassium=0.002,
            sodium=0.003,
            chloride=0.007,
        )
        cases = (
            ('phosphate complexes', solution, 7.4, 6.0),
            ('ammonia', solution | dict(ammonium=0.001, chloride=0.008), 7.4, 6.0),
            ('phosphoric acid', solution, 6.0, 3.0),
        )
        for name, totals, start, end in cases:
            with self.subTest(name):
                plan = plan_legacy_phreeqc_nitric(FertilizerTotals(**totals), start, end)
                wanted = net_charge(plan.target) - net_charge(plan.initial)
                self.assertTrue(
                    math.isclose(plan.nitric_acid_molal, wanted, rel_tol=1e-6),
                    (plan.nitric_acid_molal, wanted),
                )


class StruviteMixtureTests(unittest.TestCase):
    def close(self, value, expected, rel=1e-8):
        self.assertTrue(math.isclose(value, expected, rel_tol=rel), (value, expected))

    def test_mixture_conserves_magnesium_and_phosphate(self):
        for ph in (6.0, 8.0):
            with self.subTest(ph=ph):
                s = struvite_mixture_speciation(0.002, 0.001, 0.003, 0.05, ph, 0.08)
                mg, po4 = s.free_magnesium_molal, s.free_phosphate_molal
                self.close(metal_total(mg, po4, ph, 0.08, (MG_PO4, MG_HPO4, MG_H2PO4)), 0.002)
                self.close(phosphate_total(po4, ph, 0.08, sodium=0.05, magnesium=mg), 0.003)

    def test_charge_balanced_ionic_strength_counts_every_ion(self):
        s = solve_charge_balanced_struvite_mixture(
            0.001, 0.002, 0.001, 0.003, 0.002, calcium_molal=0.004, sulfate_molal=0.005
        )
        phosphate = orthophosphate_speciation(0.001, s.ph, s.ionic_strength)
        expected = 0.5 * (
            4 * s.mixture.free_magnesium_molal
            + s.mixture.ammonium_molal
            + 0.003
            + 0.002
            + 4 * s.free_calcium_molal
            + 4 * s.free_sulfate_molal
            + 9 * phosphate.po4_molal
            + 4 * phosphate.hpo4_molal
            + phosphate.h2po4_molal
        )
        self.assertAlmostEqual(s.ionic_strength, expected, places=8)


class DeclaredCompositionTests(unittest.TestCase):
    def test_ch_micro_assay_converts_with_the_element_molar_masses(self):
        totals = ChMicroProductDose(1.0).totals()
        expected = dict(
            iron=0.0700 / 55.845,
            manganese=0.0200 / 54.938044,
            zinc=0.0040 / 65.38,
            copper=0.0011 / 63.546,
            boron=0.0130 / 10.81,
            molybdate=0.0005 / 95.95,
        )
        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertTrue(math.isclose(getattr(totals, name), value, rel_tol=1e-12))

    def test_acid_tables_build_each_molar_mass_from_the_credited_element(self):
        h, c, o = 1.00794, 12.0107, 15.9994
        nitrogen, phosphorus, sulfur = 14.0067, 30.973762, 32.06
        expected = {
            'HNO3': ('NO3-', h + nitrogen + 3 * o, {'N_NO3': nitrogen}),
            'H3PO4': ('PO4-3', 3 * h + phosphorus + 4 * o, {'P': phosphorus}),
            'H2SO4': ('SO4-2', 2 * h + sulfur + 4 * o, {'S': sulfur}),
            'C6H8O7': ('Citrate-3', 6 * c + 8 * h + 7 * o, {}),
        }
        self.assertEqual(set(ACIDS), set(expected))
        for formula, (ion, molar_mass, nutrients) in expected.items():
            direction, _, planned_mass, planned_nutrients = REAGENTS[formula]
            self.assertEqual((direction, ACIDS[formula][0]), ('acid', ion))
            for found, credited in (ACIDS[formula][1:], (planned_mass, planned_nutrients)):
                with self.subTest(formula=formula, mass=found):
                    self.assertTrue(math.isclose(found, molar_mass, rel_tol=1e-12))
                    self.assertEqual(credited, nutrients)


if __name__ == '__main__':
    unittest.main()
