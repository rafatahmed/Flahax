# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Published files carry no maintainer's home path, and local folders stay local.

Audit 2026-12-02: issue #436 (local paths in a PHREEQC capture and in the brand archive)
and issue #435 (run records not ignored, agent notes shipped in the source distribution).
"""

from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

from tools import phreeqc_evidence as evidence

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ('tests/fixtures', 'docs/site/_static')
# A user's home folder on Windows, Linux or macOS. "<TMP>/home/..." is a placeholder, so a
# POSIX path counts only where it starts one.
HOME_PATH = re.compile(rb'[A-Za-z]:[\\/]+Users[\\/]+\w|(?<![\w>.])/(?:home|Users)/\w')
BRAND = ROOT / 'docs/site/_static/brand/v2'
LOCAL_FOLDERS = ('/outputs/', '/work/', '/.warroom/')


def contents(path):
    """The bytes of a file, or of each member of an archive, with a name for each."""
    if path.suffix != '.zip':
        yield str(path.relative_to(ROOT)), path.read_bytes()
        return
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            yield f'{path.relative_to(ROOT)}:{name}', archive.read(name)


class PublishedPathTests(unittest.TestCase):
    def test_no_published_file_names_a_home_folder(self):
        found = [
            name
            for folder in PUBLISHED
            for path in sorted((ROOT / folder).rglob('*'))
            if path.is_file()
            for name, data in contents(path)
            if HOME_PATH.search(data)
        ]
        self.assertEqual(found, [])

    def test_the_brand_archive_holds_the_published_brand_files(self):
        archive = BRAND / 'flahax-brand-v2.zip'
        if not archive.exists():
            self.skipTest('repository-checkout-only check')
        with zipfile.ZipFile(archive) as bundle:
            for name in bundle.namelist():
                with self.subTest(name):
                    packed, published = bundle.read(name), (BRAND / name).read_bytes()
                    if name.endswith('.json'):
                        # Compare lines: a Windows checkout may end them differently.
                        packed, published = packed.splitlines(), published.splitlines()
                    self.assertEqual(packed, published)

    def test_a_capture_records_the_database_by_a_relative_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / 'private' / 'minteq-flahax.dat'
            folder = Path(tmp) / 'capture'
            line = f'Database file: {database}\r\n'.encode()

            def phreeqc(command, cwd, **options):
                (cwd / 'case.out').write_bytes(line)
                (cwd / 'case.sel').write_text('pH pct_err\n6.0 0.0\n')
                return SimpleNamespace(returncode=0, stdout=line, stderr=b'')

            with mock.patch.object(evidence.subprocess, 'run', phreeqc):
                evidence.execute('phreeqc', database, folder, 'case', 'END\n')
            for name in ('case.out', 'case.screen'):
                with self.subTest(name):
                    self.assertEqual(
                        (folder / name).read_bytes(),
                        b'Database file: reference/minteq-flahax.dat\r\n',
                    )


class LocalFolderTests(unittest.TestCase):
    def test_run_records_and_audit_notes_are_ignored(self):
        if not (ROOT / '.gitignore').exists():
            self.skipTest('repository-checkout-only check')
        lines = (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()
        for folder in LOCAL_FOLDERS:
            with self.subTest(folder):
                self.assertIn(folder, lines)

    def test_agent_notes_stay_out_of_the_source_distribution(self):
        lines = (ROOT / 'MANIFEST.in').read_text(encoding='utf-8').splitlines()
        self.assertIn('prune docs/agents', lines)


if __name__ == '__main__':
    unittest.main()
