# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Saved answers and laboratory reports work without the interactive adapters (#556)."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from flahax import lab_workbook, mix_cli, mix_store, planning_cli
from flahax.delivery_contracts import DeliveryError
from tests.mix_cli_support import GOOD_SESSION


class ApplicationBoundaryTests(unittest.TestCase):
    def test_store_round_trip_and_review_without_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            store = mix_store.Store(Path(folder))
            with patch.dict(sys.modules, {'flahax.mix_cli': None}):
                path = store.save('sessions', 'sample', GOOD_SESSION)
                saved = store.load('sessions', 'sample')
                mix_store.verify_session(store, saved)
                stale = dict(saved, saved_state=dict(saved['saved_state'], sources={}))
                with self.assertRaises(DeliveryError) as caught:
                    mix_store.verify_session(store, stale)
                self.assertEqual(caught.exception.code, 'stale_session')
                reviewed = mix_store.migrate_session(store, stale)
                mix_store.verify_session(store, reviewed)
            self.assertEqual(reviewed, saved)
            self.assertEqual(mix_cli.load_session(path), saved)
            self.assertEqual(mix_store.session_inputs(saved), GOOD_SESSION)

    def test_invalid_answers_have_the_same_field_and_path(self):
        invalid = dict(GOOD_SESSION, ph=True)
        with tempfile.TemporaryDirectory() as folder:
            store = mix_store.Store(Path(folder))
            path = store.path('sessions', 'bad')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(invalid), encoding='utf-8')
            with self.assertRaises(DeliveryError) as cli:
                mix_cli.load_session(path)
            with patch.dict(sys.modules, {'flahax.mix_cli': None}):
                for action, args, label in (
                    (store.load, ('sessions', 'bad'), path),
                    (store.save, ('sessions', 'new', invalid), 'new'),
                    (mix_store.migrate_session, (store, invalid), 'migration'),
                ):
                    with self.subTest(label=label):
                        with self.assertRaises(DeliveryError) as caught:
                            action(*args)
                        self.assertEqual(caught.exception.code, 'invalid_session')
                        self.assertEqual(
                            str(caught.exception),
                            str(cli.exception).replace(str(path), str(label)),
                        )
            self.assertFalse(store.path('sessions', 'new').exists())

    def test_workbook_uses_the_same_ratio_and_json_contract_without_cli(self):
        example = Path(__file__).resolve().parents[1] / 'examples/steiner-real-water.json'
        request = json.loads(example.read_text(encoding='utf-8'))
        expected = planning_cli.execute('ratio', request)
        expected['workbook_import'] = {'sheet': 'Batch'}
        output = io.StringIO()
        with (
            patch.object(
                lab_workbook, 'load_lab_workbook', return_value=(request, {'sheet': 'Batch'})
            ),
            patch.dict(sys.modules, {'flahax.planning_cli': None}),
            redirect_stdout(output),
        ):
            self.assertEqual(lab_workbook.main(['example.xlsx']), 1)
        self.assertEqual(
            output.getvalue(),
            json.dumps(planning_cli.serializable(expected), allow_nan=False, indent=2) + '\n',
        )
