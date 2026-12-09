# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Output folders and saved items are written safely, and output bytes are reproducible.

Audit 2026-12-02, issues #419, #426, #427, #428 and #433.
"""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from flahax import DeliveryError, batch_cli, mix_cli, mix_store
from flahax.output_folder import check_writable, write_folder

ROOT = Path(__file__).resolve().parent.parent


def batch(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = batch_cli.main(
                ['--formula', 'Strawberry Drip Irrigation (schundler.com)', '--water', 'ro', *argv]
            )
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def leftovers(self):
        return sorted(p.name for p in self.root.iterdir())


class WritableBeforeTheCalculationTests(Folder):
    """#419: a minute of calculation was lost to an output folder that could not be written."""

    def test_a_folder_that_cannot_be_created_is_refused_before_any_calculation(self):
        blocker = self.root / 'a-file'
        blocker.write_text('x')
        with mock.patch.object(batch_cli, 'build') as build:
            code, _, err = batch('--output', str(blocker / 'out'))
        self.assertEqual(code, 1)
        build.assert_not_called()
        self.assertIn('cannot write', err)
        self.assertNotIn('Traceback', err)

    def test_check_writable_leaves_nothing_behind(self):
        check_writable(self.root / 'sub' / 'out')
        self.assertFalse((self.root / 'sub' / 'out').exists())
        self.assertEqual(os.listdir(self.root / 'sub'), [])

    def test_check_writable_names_the_folder_when_it_cannot_be_made(self):
        blocker = self.root / 'a-file'
        blocker.write_text('x')
        with self.assertRaises(DeliveryError) as raised:
            check_writable(blocker / 'out')
        self.assertEqual(raised.exception.code, 'output_unwritable')
        self.assertIn(str(blocker), str(raised.exception))

    def test_the_line_mode_refuses_an_unwritable_folder_before_calculating(self):
        blocker = self.root / 'a-file'
        blocker.write_text('x')
        said = []
        with (
            mock.patch.object(mix_cli, 'interview', return_value=('mine', {'depth': 1}, [])),
            mock.patch.object(mix_cli, 'options_for') as options,
            mock.patch.object(mix_cli, 'run_batch') as run,
        ):
            code = mix_cli.main(
                ['--plain', '--output', str(blocker / 'out')],
                ask=lambda *a: '',
                say=said.append,
                store=mix_store.Store(self.root / 'home'),
            )
        self.assertEqual(code, 1)
        options.assert_not_called()
        run.assert_not_called()
        self.assertTrue(any('cannot write' in line for line in said))

    def test_the_line_mode_reports_a_failed_write_after_the_calculation(self):
        said = []
        with (
            mock.patch.object(mix_cli, 'interview', return_value=('mine', {'depth': 1}, [])),
            mock.patch.object(mix_cli, 'options_for'),
            mock.patch.object(mix_cli, 'run_batch', return_value={'status': 'ready'}),
            mock.patch.object(
                mix_cli, 'write_sheets', side_effect=DeliveryError('output_unwritable', 'full')
            ),
        ):
            code = mix_cli.main(
                ['--plain', '--output', str(self.root / 'out')],
                ask=lambda *a: '',
                say=said.append,
                store=mix_store.Store(self.root / 'home'),
            )
        self.assertEqual(code, 1)
        self.assertIn('flahax mix: full', said)


class WholeFolderTests(Folder):
    """#426: sheets were written one by one, so a failure left a partial folder."""

    def test_a_successful_write_leaves_only_the_final_folder(self):
        write_folder(self.root / 'out', {'a.html': 'A', 'summary.json': '{}'})
        self.assertEqual(self.leftovers(), ['out'])
        self.assertEqual(sorted(os.listdir(self.root / 'out')), ['a.html', 'summary.json'])

    def test_a_failure_part_way_leaves_no_folder_and_saves_the_summary_elsewhere(self):
        real = Path.write_bytes
        calls = []

        def failing(path, data):
            calls.append(path.name)
            if len(calls) == 2:
                raise OSError(28, 'No space left on device')
            return real(path, data)

        with mock.patch.object(Path, 'write_bytes', failing):
            with self.assertRaises(DeliveryError) as raised:
                write_folder(self.root / 'out', {'a.html': 'A', 'summary.json': '{"x": 1}'})
        self.assertEqual(self.leftovers(), [])
        message = str(raised.exception)
        self.assertIn('No space left', message)
        saved = Path(message.split('saved the summary to ')[1].rstrip('.'))
        self.addCleanup(saved.unlink)
        self.assertEqual(saved.read_text(), '{"x": 1}')

    def test_a_failure_without_a_summary_just_cleans_up(self):
        with mock.patch.object(Path, 'write_bytes', side_effect=OSError(13, 'denied')):
            with self.assertRaises(DeliveryError) as raised:
                write_folder(self.root / 'out', {'a.html': 'A'})
        self.assertNotIn('saved the summary', str(raised.exception))
        self.assertEqual(self.leftovers(), [])

    def test_an_interrupt_cleans_up_and_is_not_swallowed(self):
        with mock.patch.object(Path, 'write_bytes', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                write_folder(self.root / 'out', {'a.html': 'A'})
        self.assertEqual(self.leftovers(), [])

    def test_a_folder_that_appeared_meanwhile_is_not_replaced(self):
        (self.root / 'out').mkdir()
        (self.root / 'out' / 'keep.txt').write_text('mine')
        with self.assertRaises(DeliveryError) as raised:
            write_folder(self.root / 'out', {'a.html': 'A'})
        self.assertEqual(raised.exception.code, 'output_exists')
        self.assertEqual(self.leftovers(), ['out'])
        self.assertEqual((self.root / 'out' / 'keep.txt').read_text(), 'mine')

    def test_the_batch_command_writes_every_sheet_and_leaves_no_temporary_folder(self):
        # --quiet: without progress lines (#525) a clean run writes nothing to stderr.
        code, _, err = batch('--output', str(self.root / 'out'), '--quiet')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.leftovers(), ['out'])
        self.assertIn('summary.json', os.listdir(self.root / 'out'))

    def test_the_batch_command_reports_a_failed_write_without_a_traceback(self):
        with mock.patch.object(Path, 'write_bytes', side_effect=OSError(28, 'full')):
            code, _, err = batch('--output', str(self.root / 'out'))
        self.assertEqual(code, 1)
        self.assertIn('flahax batch:', err)
        self.assertNotIn('Traceback', err)
        self.assertNotIn('out', [n for n in self.leftovers() if n == 'out'])

    def test_the_line_mode_writes_through_the_same_helper(self):
        summary = dict(title='t', status='ready', volumetric_stocks=None)
        session = {'depth': 1}
        with (
            mock.patch.object(mix_cli, 'render', return_value={'summary.json': '{}'}),
        ):
            files = mix_cli.write_sheets(
                dict(summary, volumetric_stocks={}), session, self.root / 'out'
            )
        self.assertEqual(files, ['summary.json'])
        self.assertEqual(self.leftovers(), ['out'])


class SavedItemTests(Folder):
    """#427 and #433: a saved item is never silently replaced and is flushed to disk."""

    def store(self):
        return mix_store.Store(self.root / 'home')

    def test_a_name_checked_as_new_is_not_overwritten_by_another_session(self):
        store = self.store()
        data = {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0}
        store.claim('waters', 'well')
        other = self.store()
        other.save('waters', 'well', {'mg_per_litre': {'Ca': 1}, 'measured_ph': 6.0})
        with self.assertRaises(DeliveryError) as raised:
            store.save('waters', 'well', data)
        self.assertEqual(raised.exception.code, 'item_exists')
        self.assertEqual(other.load('waters', 'well')['measured_ph'], 6.0)
        self.assertEqual(
            [p.name for p in (self.root / 'home' / 'waters').iterdir()], ['well.json']
        )

    def test_a_claimed_name_is_saved_once_and_can_then_be_updated(self):
        store = self.store()
        store.claim('waters', 'well')
        store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        store.save('waters', 'well', {'mg_per_litre': {'Ca': 41}, 'measured_ph': 7.0})
        self.assertEqual(store.load('waters', 'well')['mg_per_litre']['Ca'], 41)
        self.assertEqual(
            [p.name for p in (self.root / 'home' / 'waters').iterdir()], ['well.json']
        )  # no temporary copy is left behind (#490)

    def test_a_temporary_copy_that_cannot_be_removed_does_not_fail_the_save(self):
        store = self.store()
        store.claim('waters', 'well')
        with mock.patch.object(Path, 'unlink', side_effect=PermissionError(13, 'in use')):
            store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        self.assertEqual(store.load('waters', 'well')['mg_per_litre']['Ca'], 40)

    def test_an_unclaimed_name_still_replaces(self):
        store = self.store()
        store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        store.save('waters', 'well', {'mg_per_litre': {'Ca': 50}, 'measured_ph': 7.0})
        self.assertEqual(store.load('waters', 'well')['mg_per_litre']['Ca'], 50)

    def test_a_filesystem_without_links_falls_back_to_a_recheck(self):
        store = self.store()
        store.claim('waters', 'well')
        with mock.patch.object(os, 'link', side_effect=OSError(1, 'not supported')):
            store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
            store.claim('waters', 'well')
            with self.assertRaises(DeliveryError) as raised:
                store.save('waters', 'well', {'mg_per_litre': {'Ca': 1}, 'measured_ph': 7.0})
        self.assertEqual(raised.exception.code, 'item_exists')

    def test_the_file_is_flushed_before_it_replaces_the_item(self):
        store = self.store()
        with mock.patch.object(os, 'fsync') as fsync:
            store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        fsync.assert_called_once()

    def test_a_briefly_locked_target_is_retried(self):
        store = self.store()
        real = os.replace
        attempts = []

        def flaky(source, target):
            attempts.append(1)
            if len(attempts) < 3:
                raise PermissionError(13, 'in use')
            return real(source, target)

        with mock.patch.object(os, 'replace', flaky), mock.patch('time.sleep'):
            store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        self.assertEqual(len(attempts), 3)
        self.assertEqual(store.load('waters', 'well')['measured_ph'], 7.0)

    def test_a_target_that_stays_locked_is_a_named_error_and_leaves_no_temporary_file(self):
        store = self.store()
        with (
            mock.patch.object(os, 'replace', side_effect=PermissionError(13, 'in use')),
            mock.patch('time.sleep'),
        ):
            with self.assertRaises(DeliveryError) as raised:
                store.save('waters', 'well', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        self.assertEqual(raised.exception.code, 'item_locked')
        self.assertEqual(os.listdir(self.root / 'home' / 'waters'), [])

    def test_choosing_a_new_name_claims_it_and_replacing_does_not(self):
        store = self.store()
        store.save('waters', 'old', {'mg_per_litre': {'Ca': 40}, 'measured_ph': 7.0})
        prompts = mix_cli.Prompts(lambda *a: '', lambda *a: None)
        with mock.patch.object(prompts, 'text', return_value='fresh'):
            self.assertEqual(prompts.new_name(store, 'waters', 'Name'), 'fresh')
        self.assertIn(('waters', 'fresh'), store.claimed)
        with (
            mock.patch.object(prompts, 'text', return_value='old'),
            mock.patch.object(prompts, 'choose', return_value=1),
        ):
            self.assertEqual(prompts.new_name(store, 'waters', 'Name'), 'old')
        self.assertNotIn(('waters', 'old'), store.claimed)


class ReproducibleBytesTests(unittest.TestCase):
    """#428: set iteration order made the same input print different JSON."""

    CODE = (
        'import json\n'
        'from tests.test_recipe_fault_injection import REQUEST, products\n'
        'from flahax.ratio_recipe import plan_ratio_recipe\n'
        'r = plan_ratio_recipe(**dict(REQUEST, products=products()))\n'
        'print(json.dumps(r, default=str))\n'
    )

    def test_a_ratio_plan_is_the_same_bytes_under_every_hash_seed(self):
        outputs = set()
        for seed in ('1', '2', '3'):
            env = dict(
                os.environ, PYTHONHASHSEED=seed, PYTHONPATH=f'{ROOT / "src"}{os.pathsep}{ROOT}'
            )
            run = subprocess.run(
                [sys.executable, '-c', self.CODE],
                env=env,
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            outputs.add(run.stdout)
        self.assertEqual(len(outputs), 1)


if __name__ == '__main__':
    unittest.main()
