# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Check source scan accounting without timing a solver in CI."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from flahax import canonical_result
from flahax.delivery_contracts import DeliveryError
from flahax.mix_store import Store, verify_session
from tests.mix_cli_support import GOOD_SESSION
from tests.test_performance_budgets import ready_batch
from tools import source_hash_profile as profile


class SourceHashProfileTests(unittest.TestCase):
    def test_scan_time_is_part_of_elapsed_time(self):
        def pair():
            return canonical_result.package_sources(), canonical_result.package_sources()

        first, second = {'a.py': 'one'}, {'a.py': 'two'}
        with (
            patch.object(canonical_result, 'package_sources', side_effect=[first, second]),
            patch.object(profile, 'perf_counter_ns', side_effect=[0, 2, 5, 8, 13, 20]),
        ):
            result, sample = profile._measure(pair)
        self.assertEqual(result, (first, second))
        self.assertEqual(sample['elapsed_ns'], 20)
        self.assertEqual(sample['scan_count'], 2)
        self.assertEqual(sample['scan_ns'], 8)
        self.assertEqual(sample['scan_percent'], 40)
        self.assertEqual([s['ns'] for s in sample['scans']], [3, 5])

    def test_report_excludes_warmup_and_attributes_each_read(self):
        def batch(options):
            record = canonical_result.CanonicalResult.capture({}, {'salts': []})
            record.verify({}, [])
            return ready_batch() | {'calculation_identity': {'source_sha256': 'test'}}

        output = io.StringIO()
        with (
            patch('flahax.batch_request.run_batch', side_effect=batch) as run,
            patch.object(canonical_result, 'package_sources', return_value={'a.py': 'one'}),
            redirect_stdout(output),
        ):
            runpy.run_path(profile.__file__, run_name='__main__')
        samples = json.loads(output.getvalue())['samples']
        self.assertEqual(len(samples), 5)
        self.assertEqual(run.call_count, 6)
        for sample in samples:
            for key, callers in (
                ('batch', ['capture', 'verify']),
                ('fresh', ['bind_session', 'verify_session']),
                ('reviewed', ['bind_session', 'verify_session', 'verify_session']),
            ):
                scans = sample[key]['scans']
                self.assertEqual([s['caller'] for s in scans], callers)
                self.assertTrue(all(s['files'] == 1 for s in scans))

    def test_failed_verification_restores_the_source_reader(self):
        with (
            TemporaryDirectory() as root,
            patch.object(
                canonical_result, 'package_sources', side_effect=[{'a': '1'}, {}]
            ) as read,
        ):
            with self.assertRaises(DeliveryError) as caught:
                profile._session(Store(root), GOOD_SESSION, review=False)
            self.assertEqual(caught.exception.code, 'stale_session')
            self.assertIs(canonical_result.package_sources, read)

    def test_same_size_and_timestamp_cannot_hide_changed_content(self):
        with TemporaryDirectory() as root:
            store = Store(Path(root) / 'home')
            package = Path(root) / 'package'
            package.mkdir()
            for name in ('model.py', 'data.json'):
                path = package / name
                with (
                    self.subTest(name=name),
                    patch.object(canonical_result, '__file__', str(path)),
                ):
                    path.write_bytes(b'1')
                    before = path.stat()
                    record = canonical_result.CanonicalResult.capture({}, {'salts': []})
                    store.save('sessions', 'sample', GOOD_SESSION)
                    saved = store.load('sessions', 'sample')
                    record.verify({}, [])
                    verify_session(store, saved)
                    path.write_bytes(b'2')
                    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
                    self.assertEqual(path.stat().st_mtime_ns, before.st_mtime_ns)
                    with self.assertRaises(DeliveryError) as result:
                        record.verify({}, [])
                    self.assertEqual(result.exception.code, 'canonical_result_mismatch')
                    with self.assertRaises(DeliveryError) as session:
                        verify_session(store, saved)
                    self.assertEqual(session.exception.code, 'stale_session')

    def test_invalid_repeats_fail_before_reading_fixtures_or_running_a_batch(self):
        for repeats in (True, False, 1.5, 1.0, 0, -1, '2', None):
            with (
                self.subTest(repeats=repeats),
                patch.object(Path, 'read_text') as read,
                patch.object(profile, 'run_batch') as run,
            ):
                with self.assertRaisesRegex(ValueError, 'positive'):
                    profile.profile(repeats)
                read.assert_not_called()
                run.assert_not_called()

    def test_one_repeat_keeps_the_second_round_only(self):
        summary = ready_batch() | {'calculation_identity': {'source_sha256': 'test'}}
        with (
            patch.object(
                profile, '_measure', side_effect=[(summary, 'warmup'), (summary, 'timed')]
            ),
            patch.object(
                profile, '_session', side_effect=['first', 'second', 'fresh', 'reviewed']
            ),
        ):
            samples = profile.profile(1)['samples']
        self.assertEqual(samples, [dict(batch='timed', fresh='fresh', reviewed='reviewed')])

    def test_invalid_measurements_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'No package'):
            profile._measure(lambda: None)
        with patch.object(profile, '_measure', return_value=({}, {})):
            with self.assertRaisesRegex(ValueError, 'versioned'):
                profile._session(None, GOOD_SESSION, review=False)
        with patch.object(profile, '_measure', return_value=({'status': 'blocked'}, {})):
            with self.assertRaises(profile.budgets.SearchOutcomeError):
                profile.profile(1)
