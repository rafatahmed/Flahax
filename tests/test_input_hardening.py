# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Malformed input is refused by name, never turned into a different recipe or a traceback.

Audit 2026-12-02, issues #413, #416, #417, #422, #423, #430 and #434.
"""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from flahax.__main__ import main
from flahax.composition import InputError
from flahax.inputs import DeliveryError, number, read_json
from flahax.planning_cli import recommend_request
from flahax.water_input import read_water

GOOD_SALT = {'id': 'k', 'name': 'Potassium nitrate', 'elements': {'K': 38.67, 'N_NO3': 13.85}}
GOOD_REQUEST = {'salts': [GOOD_SALT], 'targets': {'K': 100}}


def run(*argv, stdin=''):
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch('sys.argv', ['flahax', *argv]),
        mock.patch('sys.stdin', io.StringIO(stdin)),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = main()
    return code, out.getvalue(), err.getvalue()


class TempFiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name, content):
        path = self.folder / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding='utf-8')
        return path

    def water(self, **extra):
        data = {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0, **extra}
        return self.write('water.json', json.dumps(data))


class DuplicateKeyTests(TempFiles):
    """#413: a repeated key used to be last-one-wins, so a merged water file became RO water."""

    def test_a_repeated_key_in_a_file_is_refused_by_name(self):
        path = self.write(
            'w.json', '{"measured_ph": 7, "mg_per_litre": {"Ca": 40}, "measured_ph": 8}'
        )
        with self.assertRaises(DeliveryError) as raised:
            read_json(path, 'water')
        self.assertEqual(raised.exception.code, 'duplicate_key')
        self.assertIn('measured_ph', str(raised.exception))
        self.assertIn(str(path), str(raised.exception))

    def test_a_repeated_key_inside_a_nested_object_is_refused(self):
        path = self.write('w.json', '{"mg_per_litre": {"Ca": 40, "Ca": 80}}')
        with self.assertRaises(DeliveryError) as raised:
            read_json(path, 'water')
        self.assertEqual(raised.exception.code, 'duplicate_key')
        self.assertIn('Ca', str(raised.exception))

    def test_a_water_file_with_mg_per_litre_twice_is_not_read_as_ro_water(self):
        path = self.write(
            'w.json',
            '{"mg_per_litre": {"Ca": 40}, "measured_ph": 7, "mg_per_litre": {}}',
        )
        with self.assertRaises(DeliveryError) as raised:
            read_water(str(path))
        self.assertEqual(raised.exception.code, 'duplicate_key')

    def test_recommend_on_stdin_refuses_a_repeated_target(self):
        text = json.dumps({'salts': [GOOD_SALT]}).replace(
            '}]}', '}], "targets": {"K": 200, "K": 5}}'
        )
        code, out, err = run(stdin=text)
        self.assertEqual((code, out), (1, ''))
        self.assertIn('duplicate', err.lower())
        self.assertIn('K', err)

    def test_a_planning_command_on_stdin_refuses_a_repeated_key(self):
        code, out, err = run('ec', stdin='{"a": 1, "a": 2}')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('duplicate', err.lower())

    def test_distinct_keys_still_load(self):
        path = self.write('ok.json', '{"a": {"x": 1}, "b": {"x": 2}}')
        self.assertEqual(read_json(path, 'x'), {'a': {'x': 1}, 'b': {'x': 2}})


class UnknownWaterKeyTests(TempFiles):
    """#416: a misspelled top-level water key was dropped without a word."""

    def test_a_misspelled_alkalinity_key_is_refused_with_the_right_spelling(self):
        path = self.water(alkalinity_meq_per_liter=4.0)
        with self.assertRaises(DeliveryError) as raised:
            read_water(str(path))
        self.assertEqual(raised.exception.code, 'unknown_field')
        self.assertIn('alkalinity_meq_per_liter', str(raised.exception))
        self.assertIn('alkalinity_meq_per_litre', str(raised.exception))

    def test_any_other_unknown_top_level_key_is_refused(self):
        with self.assertRaises(DeliveryError) as raised:
            read_water(str(self.water(colour='clear')))
        self.assertEqual(raised.exception.code, 'unknown_field')
        self.assertIn('colour', str(raised.exception))

    def test_every_documented_key_is_still_accepted(self):
        path = self.water(id='well-1', alkalinity_meq_per_litre=2.0, below_detection={'Fe': 0.01})
        label, nutrients, _ = read_water(str(path))
        self.assertIn('well-1', label)
        self.assertEqual(nutrients['Ca'], 40.0)


class SaltRowTests(unittest.TestCase):
    """#417: a malformed salt row crashed the default command with a traceback."""

    BAD_ROWS = {
        'no elements': {'id': 'x', 'name': 'x'},
        'no id': {'name': 'x', 'elements': {'K': 1}},
        'no name': {'id': 'x', 'elements': {'K': 1}},
        'row is a number': 1,
        'elements is a list': {'id': 'x', 'name': 'x', 'elements': [1]},
        'empty id': {'id': ' ', 'name': 'x', 'elements': {'K': 1}},
    }

    def test_each_malformed_row_is_an_input_error_naming_the_row(self):
        for label, row in self.BAD_ROWS.items():
            with self.subTest(label), self.assertRaises(InputError) as raised:
                recommend_request({'salts': [GOOD_SALT, row], 'targets': {'K': 100}})
            self.assertIn('salt 2', str(raised.exception))

    def test_the_command_exits_one_without_a_traceback(self):
        for label, row in self.BAD_ROWS.items():
            with self.subTest(label):
                request = {'salts': [row], 'targets': {'K': 100}}
                code, out, err = run(stdin=json.dumps(request))
                self.assertEqual((code, out), (1, ''))
                self.assertNotIn('Traceback', err)
                self.assertIn('salt 1', err)

    def test_a_well_formed_row_still_runs(self):
        code, out, err = run(stdin=json.dumps(GOOD_REQUEST))
        self.assertEqual((code, err), (0, ''))
        self.assertIn('"K"', out)


class HugeNumberTests(unittest.TestCase):
    """#422: an enormous integer overflowed float() into a traceback."""

    HUGE = '1' + '0' * 400

    def test_the_shared_number_check_refuses_an_integer_too_large_for_a_float(self):
        with self.assertRaises(DeliveryError) as raised:
            number(10**400, 'x')
        self.assertEqual(raised.exception.code, 'invalid_value')

    def test_recommend_refuses_a_huge_target_without_a_traceback(self):
        text = json.dumps({'salts': [GOOD_SALT]}).replace(
            '}]}', '}], "targets": {"K": %s}}' % self.HUGE
        )
        code, out, err = run(stdin=text)
        self.assertEqual((code, out), (1, ''))
        self.assertNotIn('Traceback', err)
        self.assertIn('K', err)

    def test_a_planning_command_refuses_a_huge_volume_without_a_traceback(self):
        text = '{"final_volume_litres": %s}' % self.HUGE
        code, out, err = run('size', stdin=text)
        self.assertEqual((code, out), (1, ''))
        self.assertNotIn('Traceback', err)

    def test_an_integer_past_the_json_digit_limit_is_a_clean_error_everywhere(self):
        digits = '1' * 5001
        for argv, text in (
            (
                (),
                json.dumps({'salts': [GOOD_SALT]}).replace(
                    '}]}', '}], "targets": {"K": %s}}' % digits
                ),
            ),
            (('size',), '{"final_volume_litres": %s}' % digits),
        ):
            with self.subTest(argv):
                code, out, err = run(*argv, stdin=text)
                self.assertEqual((code, out), (1, ''))
                self.assertNotIn('Traceback', err)
                self.assertIn('digits', err)


class EncodingTests(TempFiles):
    """#423: an unreadable encoding lost the file name, and a BOM on stdin was refused."""

    def test_a_utf16_file_is_refused_naming_the_file_and_the_encoding(self):
        path = self.write('w.json', '{"measured_ph": 7}'.encode('utf-16'))
        with self.assertRaises(DeliveryError) as raised:
            read_json(path, 'water')
        self.assertEqual(raised.exception.code, 'invalid_encoding')
        self.assertIn(str(path), str(raised.exception))
        self.assertIn('UTF-8', str(raised.exception))

    def test_a_utf8_bom_on_stdin_is_ignored(self):
        code, _, err = run(stdin='\ufeff' + json.dumps(GOOD_REQUEST))
        self.assertEqual((code, err), (0, ''))

    def test_a_utf8_bom_on_stdin_is_ignored_by_a_planning_command_too(self):
        _, _, err = run('size', stdin='\ufeff{"final_volume_litres": 100}')
        self.assertNotIn('not valid JSON', err)


class SizeAndDepthTests(TempFiles):
    """#434: a deeply nested or oversize file crashed or exhausted the process."""

    def test_deeply_nested_json_is_a_named_error_not_a_recursion_error(self):
        path = self.write('deep.json', '[' * 200_000 + ']' * 200_000)
        with self.assertRaises(DeliveryError) as raised:
            read_json(path, 'products')
        self.assertEqual(raised.exception.code, 'invalid_json')
        self.assertIn(str(path), str(raised.exception))

    def test_deeply_nested_json_on_stdin_exits_one_without_a_traceback(self):
        for argv in ((), ('ec',)):
            with self.subTest(argv):
                code, out, err = run(*argv, stdin='[' * 200_000 + ']' * 200_000)
                self.assertEqual((code, out), (1, ''))
                self.assertNotIn('Traceback', err)

    def test_a_file_over_the_size_cap_is_refused_before_it_is_read(self):
        path = self.write('big.json', b' ' * (10 * 1024 * 1024 + 1))
        with self.assertRaises(DeliveryError) as raised:
            read_json(path, 'products')
        self.assertEqual(raised.exception.code, 'file_too_large')
        self.assertIn(str(path), str(raised.exception))

    def test_stdin_over_the_size_cap_is_refused(self):
        code, out, err = run(stdin=' ' * (10 * 1024 * 1024 + 1))
        self.assertEqual((code, out), (1, ''))
        self.assertIn('10 MB', err)


class ControlCharacterTests(unittest.TestCase):
    """#430: a name carrying terminal escape codes was printed raw."""

    ESCAPE = 'Calcium nitrate\x1b]0;PWNED\x07\x1b[2J'

    def test_a_salt_name_with_control_characters_is_refused(self):
        row = {**GOOD_SALT, 'name': self.ESCAPE}
        code, out, err = run(stdin=json.dumps({'salts': [row], 'targets': {'K': 100}}))
        self.assertEqual((code, out), (1, ''))
        self.assertIn('control character', err)
        self.assertNotIn('\x1b', err)

    def test_a_product_name_with_control_characters_is_refused_in_a_catalogue(self):
        from flahax.batch_request import _product_records

        record = {'id': 'ca', 'name': self.ESCAPE}
        with self.assertRaises(DeliveryError) as raised:
            _product_records([record], 'products')
        self.assertEqual(raised.exception.code, 'invalid_value')
        self.assertNotIn('\x1b', str(raised.exception))

    def test_ordinary_names_with_spaces_and_accents_are_kept(self):
        from flahax.batch_request import _product_records

        record = {'id': 'ca', 'name': 'Nitrate de calcium (15.5-0-0) Ca'}
        self.assertEqual(_product_records([record], 'products'), [record])


if __name__ == '__main__':
    unittest.main()
