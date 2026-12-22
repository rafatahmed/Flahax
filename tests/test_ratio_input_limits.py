# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Ratio and planning inputs are refused by name when they cannot describe a real batch."""

import ast
import copy
import json
import unittest
from pathlib import Path

from flahax import (
    InputError,
    SolventBasis,
    VolumeLitres,
    balance_water_analysis,
    plan_fertilizer_workflow,
)
from flahax.delivery_contracts import DeliveryError
from flahax.material_chemistry import material_chemistry
from flahax.planning_cli import execute

ROOT = Path(__file__).resolve().parents[1]
HUGE = 10**400
# Their records are assessed inside a handler that already names an OverflowError.
RECORD_KEYS = ('stock_evidence', 'batch_stability')
# Modules whose finiteness checks only ever see values FlahaX computed or already converted.
COMPUTED_ONLY = {
    'aqueous_model.py',
    'canonical_result.py',
    'composition.py',
    'engine.py',
    'float_sum.py',
    'inputs.py',
    'joint_active_set.py',
    'joint_linear.py',
    'joint_polishing.py',
    'joint_sensitivity.py',
    'joint_solver.py',
    'planning_request.py',
    'root_finding.py',
}


def example(name):
    return json.loads((ROOT / 'examples' / f'{name}.json').read_text(encoding='utf-8'))


def ratio_examples():
    for path in sorted((ROOT / 'examples').glob('steiner-*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        if 'cation_shares' in data:
            yield path.stem, data


def numeric_leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            if key not in RECORD_KEYS:
                yield from numeric_leaves(value, (*path, key))
    elif isinstance(node, list):
        for index in sorted({0, len(node) - 1} if node else set()):
            yield from numeric_leaves(node[index], (*path, index))
    elif type(node) in (int, float):
        yield path


def replaced(data, path, value):
    changed = copy.deepcopy(data)
    node = changed
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return changed


class WaterMassTests(unittest.TestCase):
    """#481: grams typed as kilograms turned a failing saturation check into a passing one."""

    def test_ratio_refuses_more_than_two_kilograms_of_water_per_litre(self):
        for name in ('steiner-real-water', 'steiner-commercial-ratio', 'steiner-ratio-search'):
            for mass in (20.01, 10000):
                with self.subTest(example=name, mass=mass):
                    with self.assertRaises(DeliveryError) as caught:
                        execute('ratio', dict(example(name), water_mass_kg=mass))
                    self.assertEqual(caught.exception.code, 'out_of_range')
                    self.assertIn('kg of water per litre', str(caught.exception))

    def test_ratio_accepts_two_kilograms_per_litre(self):
        result = execute('ratio', dict(example('steiner-ratio'), water_mass_kg=20))
        self.assertEqual(result['water_mass_kg'], 20)

    def test_a_solvent_basis_above_the_bound_cannot_be_built(self):
        self.assertEqual(SolventBasis(1, 2).water_mass_kg, 2)
        for volume, mass in ((1, 2.001), (100, 100000), (1e-300, 1e300)):
            with self.subTest(volume=volume, mass=mass):
                with self.assertRaisesRegex(DeliveryError, 'kg of water per litre'):
                    SolventBasis(volume, mass)

    def test_the_workflow_does_not_calculate_chemistry_on_an_impossible_mass(self):
        salt = {'id': 'kno3', 'name': 'Potassium nitrate', 'elements': {'K': 38, 'N_NO3': 13}}
        workflow = plan_fertilizer_workflow(
            [salt],
            {'K': 10},
            {},
            6.5,
            final_volume=VolumeLitres(100),
            equilibrium=dict(
                water_totals={},
                water_mass_kg=100000,
                water_analysis_id='synthetic',
                carbon_boundary='closed',
                temperature_c=25,
                phases=[],
            ),
        )
        chemistry = workflow.stages['chemistry']
        self.assertEqual((chemistry.status, chemistry.error_code), ('blocked', 'out_of_range'))
        self.assertIn('kg of water per litre', chemistry.message)


class HugeIntegerTests(unittest.TestCase):
    """#482: an integer too large for a float ended in a traceback."""

    def test_every_number_in_every_ratio_example_refuses_it(self):
        for name, data in ratio_examples():
            for path in numeric_leaves(data):
                with self.subTest(example=name, field='.'.join(map(str, path))):
                    with self.assertRaises(InputError):
                        execute('ratio', replaced(data, path, HUGE))

    def test_water_analysis_fields_absent_from_the_examples_refuse_it(self):
        totals = {'Ca+2': 0.001, 'Cl-': 0.002}
        for changes in (
            {'alkalinity_eq_per_kg': HUGE},
            {'below_detection': {'K+': HUGE}},
        ):
            with self.subTest(changes=list(changes)):
                with self.assertRaises(DeliveryError):
                    balance_water_analysis(
                        totals, measured_ph=7, temperature_c=25, analysis_id='a', **changes
                    )

    def test_a_product_ion_count_refuses_it(self):
        with self.assertRaisesRegex(DeliveryError, 'K\\+ count'):
            material_chemistry(
                {'name': 'K nitrate', 'ions': {'K+': HUGE, 'NO3-': 1}, 'elements': {'K': 38}}
            )

    def test_an_assay_that_is_too_large_for_a_float_is_refused(self):
        from flahax.composition import _cleaned_assay

        profile, problem = _cleaned_assay({'name': 'salt', 'elements': {'K': HUGE}})
        self.assertIsNone(profile)
        self.assertIn('non-numeric', problem)

    def test_no_other_module_checks_caller_numbers_with_math_isfinite(self):
        offenders = []
        for path in sorted((ROOT / 'src/flahax').glob('*.py')):
            if path.name in COMPUTED_ONLY:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                named = isinstance(node, ast.Name) and node.id == 'isfinite'
                dotted = isinstance(node, ast.Attribute) and node.attr == 'isfinite'
                if named or dotted:
                    offenders.append(f'{path.name}:{node.lineno}')
        self.assertEqual(offenders, [], 'use flahax.inputs.finite for caller-supplied numbers')


class NameTests(unittest.TestCase):
    """#483: names with hidden characters reached the terminal and the result."""

    BAD = ('K\x1b[2J', 'a\nStatus: passed', 'a\u202eb', 'a\ud800')

    def refused(self, data, named):
        with self.assertRaises(DeliveryError) as caught:
            execute('ratio', data)
        message = str(caught.exception)
        self.assertEqual(caught.exception.code, 'invalid_value', message)
        self.assertIn(named, message)
        self.assertTrue(message.isprintable(), ascii(message))

    def test_a_product_name_with_a_hidden_character_is_refused(self):
        for value in self.BAD:
            with self.subTest(value=ascii(value)):
                data = example('steiner-commercial-ratio')
                data['products'][0]['product'].update(name=value, formula='x')
                self.refused(data, 'product name')

    def test_a_water_analysis_id_with_a_hidden_character_is_refused(self):
        for value in self.BAD:
            with self.subTest(value=ascii(value)):
                data = example('steiner-real-water')
                data['water']['analysis_id'] = value
                self.refused(data, 'analysis_id')

    def test_an_unknown_nutrient_key_is_shown_escaped(self):
        data = example('steiner-commercial-ratio')
        data['products'][0]['product']['elements']['K\x1b[2J'] = 1
        with self.assertRaises(InputError) as caught:
            execute('ratio', data)
        message = str(caught.exception)
        self.assertIn(r"unknown ion 'K\x1b[2J'", message)
        self.assertTrue(message.isprintable(), ascii(message))

    def test_a_salt_assay_key_with_a_hidden_character_is_shown_escaped(self):
        from flahax.composition import _cleaned_assay

        _, problem = _cleaned_assay({'name': 'salt', 'elements': {'K\x1b[2J': 1}})
        self.assertIn(r"lists 'K\x1b[2J'", problem)


if __name__ == '__main__':
    unittest.main()
