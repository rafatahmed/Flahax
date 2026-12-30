# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Check the experimental interval separately from decision-bearing EC."""

from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import unittest

from flahax import irrigation_ec as ec
from flahax.calculated_ph import calculate_equilibrium_ph
from flahax.delivery_contracts import DeliveryError

KEY = 'phosphate_interpolation'
OPTIONS = dict(solution_id='salt', ph_mode='calculated', phase_policy='dissolved')


class ExtensionTests(unittest.TestCase):
    def test_public_result_preserves_conservative_range(self):
        totals = {'K+': 0.02, 'PO4-3': 0.02}
        r = ec.calculate_ec_from_totals(totals, **OPTIONS)
        self.assertEqual(r.status, 'range')
        self.assertIsNone(r.ec25_ms_cm)
        low, high = r.ec25_range_ms_cm
        self.assertAlmostEqual(low, 1.3763754813080193)
        self.assertAlmostEqual(high, 2.1007496666226784)
        model = json.loads(json.dumps(asdict(r)))['audit'][KEY]
        left, right = model['ec25_range_ms_cm']
        self.assertTrue(low < left < right < high)
        self.assertEqual(model['status'], 'experimental')
        self.assertEqual(set(model['contributions_ms_cm']), {'H2PO4-', 'HPO4-2'})
        self.assertEqual(r, ec.calculate_ec_from_totals(dict(reversed(totals.items())), **OPTIONS))
        with self.assertRaisesRegex(DeliveryError, KEY):
            ec.calculate_ec_from_totals(totals, audit_inputs={KEY: {}}, **OPTIONS)

    def test_eiberweiser_anchors_and_mass_basis(self):
        from tools.fit_phosphate_conductivity import extension_anchors

        derived = extension_anchors()
        # Independently convert one litre to kg solvent and mS/cm.
        for name, k, c, kg, mw, observed in (
            ('H2PO4-', 1, 0.05008, 1.00187, 0.136086, 4.588),
            ('HPO4-2', 2, 0.02983, 1.00155, 0.174176, 6.071),
        ):
            for got, want in zip(derived[name], ec._PHOSPHATE_ANCHORS[name], strict=True):
                self.assertAlmostEqual(got, want, places=9)
            m = c / (kg - c * mw)
            r = ec.calculate_ec_from_totals({'K+': k * m, 'PO4-3': m}, **OPTIONS)
            self.assertAlmostEqual(r.ionic_strength, derived[name][0], places=12)
            left, right = r.audit[KEY]['ec25_range_ms_cm']
            self.assertLessEqual(left, observed)
            self.assertGreaterEqual(right, observed)

    def test_strength_boundaries_and_partial_coverage(self):
        block = ec.load_conductivity_coefficients()['supplementary']
        start = block['fit']['max_ionic_strength']
        state = calculate_equilibrium_ph(
            {'K+': 0.02, 'PO4-3': 0.02}, carbon_boundary='closed', phases=[]
        )

        def at(i):
            return ec._ec_from_state(
                replace(state, ionic_strength=i),
                ph_mode='calculated',
                phase_policy='dissolved',
                phases=(),
                assay_residual_eq=0,
                assay_residual_percent=None,
                audit_inputs={},
            )

        self.assertNotIn(KEY, at(start).audit)
        above = at(math.nextafter(start, math.inf))
        for left, right in zip(at(start).ec25_range_ms_cm, above.audit[KEY]['ec25_range_ms_cm']):
            self.assertAlmostEqual(left, right, places=12)
        for ion, (stop, lower, upper) in ec._PHOSPHATE_ANCHORS.items():
            self.assertIn(ion, at(stop).audit[KEY]['contributions_ms_cm'])
            after = at(math.nextafter(stop, math.inf))
            self.assertNotIn(ion, after.audit.get(KEY, {}).get('contributions_ms_cm', {}))
            for n in range(1, 101):
                x = math.sqrt(start) + n / 100 * (math.sqrt(stop) - math.sqrt(start))
                strength = min(stop, x * x)
                r = at(strength)
                model = r.audit[KEY]

                def coordinate(i):
                    return math.sqrt(i) / (1 + 1.5 * math.sqrt(i))

                weight = (coordinate(strength) - coordinate(start)) / (
                    coordinate(stop) - coordinate(start)
                )
                base = ec.ionic_molal_conductivity(ion, start)
                for v, end in zip(model['contributions_ms_cm'][ion], (lower, upper)):
                    want = ((1 - weight) * base + weight * end) * state.species[ion]
                    self.assertAlmostEqual(v, want, places=12)
                lo, hi = model['ec25_range_ms_cm']
                self.assertTrue(r.ec25_range_ms_cm[0] < lo <= hi < r.ec25_range_ms_cm[1])
        self.assertNotIn(KEY, at(0.09).audit)

    def test_no_scenario_for_unsupported_or_phosphate_free_inputs(self):
        for totals, opts in (
            ({'K+': 0.02, 'Cl-': 0.02}, {}),
            ({'K+': 0.02, 'PO4-3': 0.02}, {'temperature_c': 20}),
            ({'K+': 0.099, 'PO4-3': 0.099}, {}),
        ):
            r = ec.calculate_ec_from_totals(totals, **OPTIONS, **opts)
            self.assertNotIn(KEY, r.audit)

    def test_open_assay_ends_never_copy_nominal_interpolation(self):
        band = ec.calculate_irrigation_ec_band(
            {'Potassium Monobasic Phosphate': 3.0},
            recipe_id='band',
            water=ec.DeclaredPureWater('pure'),
            ph_mode='calculated',
            phase_policy='dissolved',
        )
        self.assertIn(KEY, band['nominal'].audit)
        for end in ('minimum', 'maximum'):
            self.assertNotIn(KEY, band[end].audit)

    def test_packaged_formulas_retain_every_other_allowance(self):
        from tests.test_conductivity_page import RECORD, calculate

        rows = json.loads(RECORD.read_text(encoding='utf8'))['formulas']
        self.assertEqual(len(rows), 13)
        for row in rows:
            r = calculate(row)
            scenario = r.audit[KEY]
            parts = scenario['contributions_ms_cm']
            self.assertEqual(set(parts), {'H2PO4-', 'HPO4-2'})
            other = abs(r.unrecorded_counterions_eq_per_kgw or 0) + sum(
                m['molal'] * abs(m['charge']) for m in r.missing_species if m['name'] not in parts
            )
            for i, v in enumerate(scenario['ec25_range_ms_cm']):
                want = sum(r.contributions_ms_cm.values()) + sum(p[i] for p in parts.values())
                self.assertAlmostEqual(v, want + i * 80 * other, places=12)
                self.assertAlmostEqual(r.ec25_range_ms_cm[i], row['ec25_range_ms_cm'][i], places=9)

    def test_independent_potassium_hydrogen_phosphate_at_25c(self):
        # Muccitelli & DiAngelo (1994), doi:10.1021/je00013a037,
        # p. 132, Table 3, first K2HPO4 column. Only the first two
        # fields are measurements. The rest pin the unrefitted model
        # at 399debba to distinguish numerical drift from lab error.
        for mol_l, us_cm, strength, low, high in (
            (0.0050, 1109, 0.0145936113, 1.09048807, 1.11111941),
            (0.0100, 2080, 0.0286483484, 2.09286840, 2.20799612),
        ):
            with self.subTest(mol_l=mol_l):
                # Full formula molarity, unlike Table II's sodium
                # half-formula. Use the dilute fit's kg water/L.
                m = mol_l / 0.997047
                observed = us_cm / 1000
                result = ec.calculate_ec_from_totals(
                    {'K+': 2 * m, 'PO4-3': m}, temperature_c=25, **OPTIONS
                )
                self.assertAlmostEqual(result.ionic_strength, strength, places=9)
                scenario = result.audit[KEY]
                self.assertEqual(scenario['status'], 'experimental')
                left, right = scenario['ec25_range_ms_cm']
                self.assertAlmostEqual(left, low, places=7)
                self.assertAlmostEqual(right, high, places=7)
                self.assertEqual(left <= observed <= right, mol_l == 0.0050)
                # pp. 131-132 estimate 1-2% conductivity uncertainty
                # over the study. Check overlap at the smaller 1%,
                # separately from nominal membership. No refitting.
                self.assertLessEqual(left, observed * 1.01)
                self.assertGreaterEqual(right, observed * 0.99)
                comparison = ec.compare_measured_ec(
                    result, measured_ec25_ms_cm=observed, meter_reference_temperature_c=25
                )
                self.assertTrue(comparison['within_range'])
                self.assertIsNone(comparison['predicted_ec25_ms_cm'])

    def test_first_potassium_reading_is_sensitive_to_concentration(self):
        # Table 3 concentration uncertainty is approximately 0.2%.
        # A small change can reverse nominal membership at 5 mmol/L.
        for scale, inside in ((0.998, False), (1.002, True)):
            m = 0.005 * scale / 0.997047
            result = ec.calculate_ec_from_totals({'K+': 2 * m, 'PO4-3': m}, **OPTIONS)
            left, right = result.audit[KEY]['ec25_range_ms_cm']
            self.assertEqual(left <= 1.109 <= right, inside)
            self.assertLessEqual(left, 1.109 * 1.01)
            self.assertGreaterEqual(right, 1.109 * 0.99)

    def test_independent_disodium_phosphate_limitations(self):
        # Muccitelli & DiAngelo, Table 3, p. 132, 25 C, Na2HPO4
        # (full mol/L and microS/cm). Keep the disagreement visible.
        for c, reading, primary_contains, gap_percent in (
            (0.0050, 1090, False, 20.78748),
            (0.0100, 1821, True, 6.26236),
        ):
            with self.subTest(mol_l=c):
                m = c / 0.997047
                observed = reading / 1000
                result = ec.calculate_ec_from_totals({'Na+': 2 * m, 'PO4-3': m}, **OPTIONS)
                scenario = result.audit[KEY]
                upper = scenario['ec25_range_ms_cm'][1]
                self.assertAlmostEqual(100 * (observed - upper) / observed, gap_percent, places=4)
                self.assertLess(upper, 0.98 * observed)
                comparison = ec.compare_measured_ec(
                    result, measured_ec25_ms_cm=observed, meter_reference_temperature_c=25
                )
                self.assertEqual(comparison['within_range'], primary_contains)
                self.assertIn('primary range', scenario['qualification'])

    def test_disodium_mass_charge_and_current_accounting(self):
        for c in (0.0050, 0.0100):
            m = c / 0.997047
            totals = {'Na+': 2 * m, 'PO4-3': m}
            state = calculate_equilibrium_ph(totals, carbon_boundary='closed', phases=[])
            s = state.species
            pair = s['NaHPO4-']
            self.assertAlmostEqual(s['Na+'] + pair, 2 * m, places=10)
            phosphorus = pair + s['H3PO4'] + s['H2PO4-'] + s['HPO4-2'] + s['PO4-3']
            self.assertAlmostEqual(phosphorus, m, places=10)
            single = pair + s['OH-'] + s['H2PO4-']
            positive = s['Na+'] + s['H+']
            negative = single + 2 * s['HPO4-2'] + 3 * s['PO4-3']
            self.assertAlmostEqual(positive, negative, places=10)
            strength = (positive + single + 4 * s['HPO4-2'] + 9 * s['PO4-3']) / 2
            self.assertAlmostEqual(strength, state.ionic_strength, places=10)
            # MINTEQ log K for Na+ + HPO4-2 = NaHPO4-.
            root = math.sqrt(strength)
            gamma2 = 10 ** (-0.509 * 4 * (root / (1 + root) - 0.3 * strength))
            expected = 10 ** (13.445 - 12.375) * gamma2 * s['Na+'] * s['HPO4-2']
            self.assertAlmostEqual(pair, expected, places=10)
            # McCleskey Table 1, Na+ polynomials evaluated at 25 C.
            sodium = 50.506875 - 60.76375 * root / (1 + 1.7 * root)
            r = ec.calculate_ec_from_totals(totals, **OPTIONS)
            self.assertAlmostEqual(r.contributions_ms_cm['Na+'], sodium * s['Na+'], places=9)
            parts = r.audit[KEY]['contributions_ms_cm']
            upper = sum(r.contributions_ms_cm.values()) + sum(v[1] for v in parts.values())
            self.assertAlmostEqual(
                upper + 80 * (pair + 3 * s['PO4-3']), r.audit[KEY]['ec25_range_ms_cm'][1], places=9
            )

    def test_held_out_sodium_measurements_expose_transfer_error(self):
        path = Path(__file__).parent / 'fixtures/conductivity/pethybridge2006_table2.json'
        data = json.loads(path.read_text(encoding='utf8'))
        gaps = []
        extended = []
        for k, salt in enumerate(('NaH2PO4', 'Na2HPO4_half'), 1):
            for c, conductivity in data[salt]:
                # The second column uses half-formula units. Na and
                # c*Lambda are unchanged, phosphate is half as much.
                na = c / 997.047
                measured = c * conductivity / 1000
                r = ec.calculate_ec_from_totals({'Na+': na, 'PO4-3': na / k}, **OPTIONS)
                high = r.audit.get(KEY, {}).get('ec25_range_ms_cm', r.ec25_range_ms_cm)[1]
                gaps.append(100 * (measured - high) / measured)
                if KEY in r.audit:
                    extended.append((c, measured, high))
                    self.assertIn('sodium', r.audit[KEY]['qualification'])
                    comparison = ec.compare_measured_ec(
                        r, measured_ec25_ms_cm=measured, meter_reference_temperature_c=25
                    )
                    self.assertTrue(comparison['within_range'])
        # Reproduce the published comparison, not an accuracy gate.
        self.assertEqual(len(gaps), 22)
        self.assertAlmostEqual(min(gaps), 0.57, places=2)
        self.assertAlmostEqual(max(gaps), 1.98, places=2)
        self.assertEqual(len(extended), 1)
        c, observed, upper = extended[0]
        self.assertEqual(c, 10.291)
        self.assertAlmostEqual(observed, 0.897395782)
        self.assertAlmostEqual(upper, 0.88819, places=5)
