# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""A water file is refused by name when a value cannot describe a real water."""

import json
import tempfile
import unittest
from pathlib import Path

from flahax.delivery_contracts import DeliveryError
from flahax.water_input import read_water

HUGE = 10**400
WATER = {'id': 'well-1', 'measured_ph': 7.8, 'mg_per_litre': {'Ca': 80, 'HCO3': 197}}


class WaterFileCase(unittest.TestCase):
    def read(self, name='water.json', data=None, **changes):
        data = {**WATER, **changes} if data is None else data
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / name
            path.write_text(json.dumps(data), encoding='utf-8')
            return read_water(str(path))

    def refused(self, code, *named, **changes):
        with self.assertRaises(DeliveryError) as caught:
            self.read(**changes)
        self.assertEqual(caught.exception.code, code, str(caught.exception))
        for text in named:
            self.assertIn(text, str(caught.exception))
        self.assertLess(len(str(caught.exception)), 300)


class SolventBasisTests(WaterFileCase):
    """#476: grams typed as kilograms ended ready with a wrong conductivity and acid dose."""

    def test_more_than_two_kilograms_of_water_per_litre_is_refused(self):
        for basis in (
            {'water_mass_kg': 998, 'final_volume_litres': 1},
            {'water_mass_kg': 2.001, 'final_volume_litres': 1},
            {'final_volume_litres': 1, 'density_kg_per_litre': 998, 'nonwater_mass_kg': 0.0006},
            {'water_mass_kg': 1e300, 'final_volume_litres': 1e-300},
        ):
            with self.subTest(basis=basis):
                self.refused('out_of_range', 'kg of water per litre', **basis)

    def test_a_basis_up_to_two_kilograms_per_litre_is_read(self):
        for mass, volume in ((0.998, 1), (998, 1000), (2, 1)):
            with self.subTest(mass=mass, volume=volume):
                _, _, config = self.read(water_mass_kg=mass, final_volume_litres=volume)
                per_litre = config['concentration_basis']['water_kg_per_litre']
                self.assertEqual(per_litre, mass / volume)


class HugeIntegerTests(WaterFileCase):
    """#477: an integer too large for a float ended in a traceback."""

    def test_each_field_refuses_it_by_name(self):
        for named, changes in (
            ('Ca', {'mg_per_litre': {'Ca': HUGE, 'HCO3': 197}}),
            ('measured_ph', {'measured_ph': HUGE}),
            ('Mn', {'below_detection': {'Mn': HUGE}}),
            ('water_mass_kg', {'water_mass_kg': HUGE, 'final_volume_litres': 1}),
        ):
            with self.subTest(field=named):
                self.refused('invalid_value', named, **changes)


class MeasuredPhTests(WaterFileCase):
    def test_a_measured_ph_that_is_not_a_finite_number_is_refused(self):
        for value in (True, '7.8', None, float('nan')):
            with self.subTest(value=value):
                self.refused('invalid_value', 'measured_ph', measured_ph=value)


class WaterIdTests(WaterFileCase):
    """#478: the id reached the sheets unchecked."""

    def test_an_id_that_is_not_a_name_is_refused(self):
        for value in (None, 5, ['a'], {'a': 1}, '', '   '):
            with self.subTest(value=value):
                self.refused('invalid_value', 'water "id"', id=value)

    def test_an_id_with_a_hidden_character_is_refused(self):
        for value in ('a\x1b[2Jb', 'a\nStatus: ready', 'a‮b', 'a\ud800'):
            with self.subTest(value=ascii(value)):
                self.refused('invalid_value', 'water "id"', 'control character', id=value)

    def test_an_ordinary_name_in_any_script_is_read(self):
        name = 'Well 4 → بئر'
        label, _, _ = self.read(id=name)
        self.assertTrue(label.startswith(f'{name}: '), ascii(label))

    def test_a_file_without_an_id_takes_its_file_name(self):
        data = {key: value for key, value in WATER.items() if key != 'id'}
        label, _, _ = self.read(name='station-7.json', data=data)
        self.assertTrue(label.startswith('station-7: '), label)


class BelowDetectionTests(WaterFileCase):
    """#479: falsy values of the wrong type were ignored and any limit was accepted."""

    def test_only_an_object_is_accepted(self):
        for value in ([], 0, False, '', ['Mn'], 'Mn'):
            with self.subTest(value=value):
                self.refused('unknown_field', 'below_detection', below_detection=value)

    def test_absent_null_and_empty_object_mean_no_limits(self):
        for changes in ({}, {'below_detection': None}, {'below_detection': {}}):
            with self.subTest(changes=changes):
                self.assertEqual(self.read(**changes)[2]['below_detection'], {})

    def test_a_limit_above_what_a_litre_can_hold_is_refused(self):
        self.refused('invalid_value', 'Mn', 'more than a litre', below_detection={'Mn': 1e300})


if __name__ == '__main__':
    unittest.main()
