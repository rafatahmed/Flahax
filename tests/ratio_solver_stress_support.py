# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""N3 support: the bounded supported-domain stress cases and the check that runs one.

The 27 generated cases are spread over several test modules, six cases each (about two minutes),
so that every module runs well within five minutes.
"""

from flahax import plan_ratio_recipe
from flahax.aqueous_model import solve
from tests.ratio_allocation_cases import base_request, independent_witness
from tests.ratio_allocation_support import exercise


def stress_cases():
    result = []
    for cations in ([50, 30, 20], [51, 29, 20], [49, 31, 20]):
        for strength in (1.0, 1.1, 1.2):
            for water_factor in (0.5, 1.0, 1.5):
                req = base_request(strength)
                req['cation_shares'] = cations
                req['water']['totals_mol_kg'] = {
                    k: v * water_factor for k, v in req['water']['totals_mol_kg'].items()
                }
                name = f'c{cations[0]}_{cations[1]}_s{strength}_w{water_factor}'
                result.append(
                    (
                        name,
                        'feasible',
                        req,
                        'Independent nominal allocation witness; '
                        'uncertainty acceptance assessed separately',
                    )
                )
    return result


def sulfate_counterexample(request, grams):
    """Explicit admissible interval corner, independent of
    uncertainty-bound code.

    High source-water quantity/sulfate and sulfate-product mass; low
    nitrate/ phosphate assays, source concentrations and other product
    masses. All blend ingredient fractions share their declared 0.99 low
    multiplier in this anchor.
    """
    from flahax.product_conversion import material_inventory

    masses = {'N_NO3': 14.0067, 'P': 30.973762, 'S': 32.06}
    bases = {'N_NO3': 'NO3-', 'P': 'PO4-3', 'S': 'SO4-2'}
    amount = {
        k: request['water']['totals_mol_kg'][b] * 0.101 * 1000 * (1.01 if k == 'S' else 0.99)
        for k, b in bases.items()
    }
    for index, (product, dose) in enumerate(zip(request['products'], grams)):
        percent = material_inventory(product['product'])['nutrient_percent']
        for k in amount:
            amount[k] += (
                (round(dose, 5) + (0.001 if index == 2 else -0.001))
                * 10
                * percent.get(k, 0)
                * (1 if k == 'S' else 0.99)
                / masses[k]
            )
    sulfate = 2 * amount['S'] / (amount['N_NO3'] + amount['P'] + 2 * amount['S'])
    target = request['anion_shares'][2] / sum(request['anion_shares'])
    return dict(
        analytical_batch_mmol=amount,
        sulfate_share=sulfate,
        target=target,
        relative_error=abs(sulfate / target - 1),
    )


def stress_case(case):
    req = case[2]
    witness = independent_witness(req)
    counterexample = sulfate_counterexample(req, witness['grams'])
    if counterexample['relative_error'] <= 0.01:
        result = exercise(case, witness=witness)
        result['expected_disposition'] = 'accepted_under_declared_bounds'
    else:
        actual = plan_ratio_recipe(**req)
        rounded, check = actual['rounded_verification'], actual['uncertainty_verification']
        assert rounded['status'] == 'passed'
        assert check['status'] == 'failed' and check['failed_checks'] == ['nutrient_ratios']
        assert actual['nutrient_ceiling_reserve']['fraction'] == 0.05
        assert check['scenario_count'] == 128
        assert all(s['complete'] for s in check['ph_refinement']['scenarios'])
        assert check['all_scenario_ph_in_range']
        assert all(p['si'] < -0.3000001 for p in check['phase_maxima'].values())
        assert check['worst_concentration_relative_error'] <= 0.02
        for k, value in check['elemental_mg_l_ranges'].items():
            assert value[1] <= 0.95 * req['maximum_concentrations'][k]
        actual_witness = sulfate_counterexample(req, [r['grams'] for r in rounded['ingredients']])
        assert actual_witness['relative_error'] > 0.01
        assert (
            abs(actual_witness['sulfate_share'] * 100 - check['ratio_percent_ranges'][5][1])
            < 1e-10
        )
        assert not actual['verified'] and not actual['stable']
        assert abs(actual['charge_closure_error_mol_kg']) <= 1e-10
        result = dict(
            case=case[0],
            status='passed',
            expected_disposition='reject_uncertain_ratio',
            independent_witness=witness,
            uncertainty_counterexample=actual_witness,
            rounded_grams={r['name']: r['grams'] for r in rounded['ingredients']},
            phase_maxima=check['phase_maxima'],
            request=req,
            allocation_evidence=actual['allocation_evidence'],
            ratio_error=check['worst_ratio_relative_error'],
            count_error=check['worst_concentration_relative_error'],
            scenario_count=check['scenario_count'],
            ph_evaluations=check['ph_refinement']['total_ph_evaluations'],
            nutrient_ranges=check['elemental_mg_l_ranges'],
            charge_closure_error=actual['charge_closure_error_mol_kg'],
        )
    # Independent direct components from the witness give an additional
    # chemistry check without rerunning or weakening the public
    # uncertainty calculation.
    from flahax.product_conversion import material_inventory

    req = case[2]
    totals = {
        k: v * req['water']['source_water_mass_kg'] / req['water_mass_kg']
        for k, v in req['water']['totals_mol_kg'].items()
    }
    for product in req['products']:
        name = product['product']['name']
        for k, v in material_inventory(product['product'])['components_moles_per_gram'].items():
            totals[k] = totals.get(k, 0) + result['rounded_grams'][name] * v / req['water_mass_kg']
    maximum = dict(si=0.0, ionic_strength=0.0, residual_fraction=0.0, iterations=0)
    for ph in (6.28, 6.30, 6.32):
        cold = solve(totals, ph)
        repeated = solve(totals, ph)
        warm = solve(totals, ph, start=solve(totals, ph + 0.03))
        assert cold.species == repeated.species
        for phase in result['phase_maxima']:
            delta = abs(cold.saturation_indices[phase] - warm.saturation_indices[phase])
            assert delta < 1e-8
            maximum['si'] = max(maximum['si'], delta)
        delta = abs(cold.ionic_strength - warm.ionic_strength)
        assert delta < 1e-11
        maximum['ionic_strength'] = max(maximum['ionic_strength'], delta)
        for state in (cold, warm):
            maximum['iterations'] = max(maximum['iterations'], state.iterations)
            assert state.iterations < 1500
            for key, residual in state.residuals.items():
                fraction = abs(residual) / (1e-9 * state.totals[key] + 1e-15)
                assert fraction < 1
                maximum['residual_fraction'] = max(maximum['residual_fraction'], fraction)
    result['cold_warm_repeatability'] = maximum
    return result


CHUNK_SIZE = 6
CHUNKS = -(-len(stress_cases()) // CHUNK_SIZE)  # ceiling: one test module per chunk


def install_stress_chunk(case_class, chunk):
    """Add one test per stress case in ``chunk`` (numbered from 1) to ``case_class``."""
    chosen = stress_cases()[(chunk - 1) * CHUNK_SIZE : chunk * CHUNK_SIZE]
    if not chosen:
        raise ValueError(f'stress chunk {chunk} is empty: there are {CHUNKS} chunks')

    def install(case):
        def test(self):
            stress_case(case)

        setattr(case_class, 'test_' + case[0].replace('.', '_'), test)

    for case in chosen:
        install(case)
