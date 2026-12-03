# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Terminal lines name products and saved files the way the grower can use them."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flahax import batch_cli
from flahax.mix_cli import saved_line
from flahax.mix_store import Store


class BatchConsoleTests(unittest.TestCase):
    def test_a_numerical_residue_is_labelled_in_the_tank_list(self):
        summary = {
            'title': 'Recipe',
            'status': 'ready',
            'ph': None,
            'tanks': {
                'tanks': [
                    {
                        'name': 'A',
                        'products': [
                            {'name': 'Calcium Nitrate', 'gramsPerBatch': 812.0},
                            {'name': 'Ammonium Nitrate', 'gramsPerBatch': 9.7e-14},
                        ],
                    }
                ]
            },
        }
        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            args = ['--formula', 'x', '--water', 'ro', '--output', str(Path(directory) / 'out')]
            with (
                patch.object(batch_cli, 'build', return_value=({}, summary)),
                patch.object(batch_cli, 'write_folder'),
                contextlib.redirect_stdout(printed),
            ):
                self.assertEqual(batch_cli.main(args), 0)
        self.assertIn(
            '  Tank A: Calcium Nitrate, Ammonium Nitrate (numerical residue)\n',
            printed.getvalue(),
        )


class SavedLineTests(unittest.TestCase):
    def test_the_replay_command_names_the_saved_file(self):
        with tempfile.TemporaryDirectory() as directory:
            line = saved_line(Store(Path(directory)), "Tomato (RO) grower's")
        self.assertTrue(line.endswith('; next time: flahax mix sessions/tomato-ro-grower-s'), line)


if __name__ == '__main__':
    unittest.main()
