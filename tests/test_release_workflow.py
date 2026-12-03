# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The release builds the commit it tested, a half-finished upload can be completed, and
CI jobs are bounded and install reviewed files.

Audit 2026-12-02, issues #418, #424, #425, #431 and #432.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import runpy
import tempfile
import unittest
from unittest import mock
import urllib.error

from tools.release import pending_uploads

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github' / 'workflows'
VERSION = '1.2.3'
WHEEL, SDIST = f'flahax-{VERSION}-py3-none-any.whl', f'flahax-{VERSION}.tar.gz'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def index(files):
    """A fake PyPI opener answering with these name -> sha256 files."""

    def opener(url, timeout):
        body = {'urls': [{'filename': n, 'digests': {'sha256': d}} for n, d in files.items()]}
        return contextlib.closing(io.BytesIO(json.dumps(body).encode()))

    return opener


def source_pins(path):
    """Every exact pin of a requirement file and of the files it includes."""
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.split('#')[0].strip()
        if line.startswith('-r '):
            yield from source_pins((path.parent / line[3:].strip()).resolve())
        elif '==' in line:
            name, version = line.split('==')
            yield name.strip().lower(), version.strip()


def missing(url, timeout):
    raise urllib.error.HTTPError(url, 404, 'not found', None, io.BytesIO())


class PendingUploadTests(unittest.TestCase):
    """#424: an upload that failed between the two files burned the version."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.dist = self.root / 'dist'
        self.dist.mkdir()
        (self.dist / WHEEL).write_bytes(b'wheel')
        (self.dist / SDIST).write_bytes(b'sdist')
        self.output = self.root / 'out'

    def run_main(self, command, opener):
        argv = [command, '--version', VERSION, '--output', str(self.output)]
        if command == 'prune':
            argv += ['--dist', str(self.dist)]
        with contextlib.redirect_stdout(io.StringIO()):
            pending_uploads.main(argv, opener=opener)
        return self.output.read_text()

    def test_the_script_runs_as_a_command(self):
        script = str(ROOT / 'tools' / 'release' / 'pending_uploads.py')
        with (
            mock.patch('sys.argv', [script, '--help']),
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as stop,
        ):
            runpy.run_path(script, run_name='__main__')
        self.assertEqual(stop.exception.code, 0)

    def test_a_new_version_is_published_whole(self):
        self.assertEqual(self.run_main('guard', missing), 'publish=true\n')

    def test_a_complete_version_is_not_published_again(self):
        both = index({WHEEL: 'a', SDIST: 'b'})
        self.assertEqual(self.run_main('guard', both), 'publish=false\n')

    def test_a_half_published_version_is_published_again(self):
        self.assertEqual(self.run_main('guard', index({WHEEL: 'a'})), 'publish=true\n')

    def test_only_the_missing_file_is_left_to_upload(self):
        text = self.run_main('prune', index({WHEEL: digest(b'wheel')}))
        self.assertEqual(text, 'upload=true\n')
        self.assertEqual([p.name for p in self.dist.iterdir()], [SDIST])

    def test_nothing_is_uploaded_when_every_file_is_already_there(self):
        both = index({WHEEL: digest(b'wheel'), SDIST: digest(b'sdist')})
        self.assertEqual(self.run_main('prune', both), 'upload=false\n')
        self.assertEqual(list(self.dist.iterdir()), [])

    def test_a_published_file_that_differs_from_the_build_stops_the_release(self):
        with self.assertRaises(SystemExit) as stop:
            self.run_main('prune', index({WHEEL: digest(b'another build')}))
        self.assertIn(WHEEL, str(stop.exception))
        self.assertEqual(len(list(self.dist.iterdir())), 2)

    def test_an_index_failure_other_than_not_found_is_not_read_as_new(self):
        def broken(url, timeout):
            raise urllib.error.HTTPError(url, 503, 'unavailable', None, io.BytesIO())

        with self.assertRaises(urllib.error.HTTPError):
            self.run_main('guard', broken)


@unittest.skipUnless(importlib.util.find_spec('yaml'), 'YAML tooling unavailable')
class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import yaml

        cls.workflows = {
            path.name: yaml.load(path.read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
            for path in sorted(WORKFLOWS.glob('*.yml'))
        }

    def jobs(self):
        for name, workflow in self.workflows.items():
            for key, job in workflow['jobs'].items():
                yield f'{name}:{key}', job

    def steps(self):
        for name, job in self.jobs():
            for step in job['steps']:
                yield name, step

    def test_every_job_has_a_timeout(self):
        for name, job in self.jobs():
            with self.subTest(name):
                self.assertTrue(job.get('timeout-minutes', '').isdigit())

    def test_every_action_is_pinned_to_a_full_commit(self):
        for name, step in self.steps():
            if 'uses' in step:
                with self.subTest(f'{name}:{step["uses"]}'):
                    self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')

    def test_every_install_is_hash_checked_or_installs_only_this_project(self):
        for name, step in self.steps():
            for line in step.get('run', '').splitlines():
                if 'pip install' not in line:
                    continue
                with self.subTest(f'{name}:{line.strip()}'):
                    hashed = re.search(
                        r'pip install --require-hashes -r (\S+\.(?:txt|lock))$', line.strip()
                    )
                    local = re.search(
                        r'pip install --no-deps --no-build-isolation (-e )?\.$', line.strip()
                    )
                    self.assertTrue(hashed or local)
                    if hashed:
                        lock = (ROOT / hashed.group(1)).read_text(encoding='utf-8')
                        self.assertIn('--hash=sha256:', lock)

    def test_the_release_tests_and_builds_the_commit_the_guard_resolved(self):
        jobs = self.workflows['publish.yml']['jobs']
        self.assertEqual(jobs['guard']['outputs']['sha'], '${{ steps.check.outputs.sha }}')
        resolve = next(s for s in jobs['guard']['steps'] if s.get('id') == 'check')
        self.assertIn('git rev-parse HEAD', resolve['run'])
        for key in ('test', 'phreeqc-live', 'build', 'publish'):
            checkout = next(
                s for s in jobs[key]['steps'] if s.get('uses', '').startswith('actions/checkout@')
            )
            with self.subTest(key):
                self.assertEqual(checkout['with']['ref'], '${{ needs.guard.outputs.sha }}')
        self.assertTrue(
            any('git rev-parse HEAD' in s.get('run', '') for s in jobs['build']['steps'])
        )

    def test_the_publish_job_uploads_only_what_is_missing(self):
        steps = self.workflows['publish.yml']['jobs']['publish']['steps']
        names = [s.get('uses', s.get('run', '')) for s in steps]
        prune = next(i for i, text in enumerate(names) if 'pending_uploads.py prune' in text)
        upload = next(i for i, text in enumerate(names) if 'gh-action-pypi-publish' in text)
        self.assertLess(prune, upload)
        self.assertEqual(steps[upload]['if'], "steps.pending.outputs.upload == 'true'")

    def test_dependabot_proposes_one_change_for_each_bump(self):
        text = (ROOT / '.github' / 'dependabot.yml').read_text(encoding='utf-8')
        for folder in ('/tools/release', '/.github/requirements'):
            self.assertRegex(text, rf'package-ecosystem: pip\s+directory: {folder}\s')
        # The .in files include these, so watching them too opened every bump twice (#454).
        for folder in ('/docs/site', '/benchmarks'):
            self.assertNotIn(f'directory: {folder}', text)
        entry = text[text.index('directory: /.github/requirements') :]
        # sphinx 9 fails the Read the Docs build (#456); a ruff release reformats the tree.
        self.assertRegex(entry, r'dependency-name: sphinx\s+versions: \[">=9"\]')
        self.assertRegex(entry, r'groups:[\s\S]*exclude-patterns:\s+- ruff\s')


class LockFileTests(unittest.TestCase):
    """#454: CI installs only the locks, so a source pin the lock lacks is never tested."""

    def test_dependabot_cannot_rewrite_a_lock(self):
        # #458: it regenerated them without setuptools. It reads .txt and .in, not .lock.
        folder = ROOT / '.github' / 'requirements'
        for text_file in folder.glob('*.txt'):
            text = text_file.read_text(encoding='utf-8')
            with self.subTest(text_file.name):
                # What Dependabot takes for a compiled lock: a source's name, or its own.
                self.assertFalse(text_file.with_suffix('.in').exists())
                self.assertNotIn('--output-file', text)
                self.assertNotIn('--hash', text)
        for source in folder.glob('*.in'):
            lock = source.with_suffix('.lock').read_text(encoding='utf-8')
            with self.subTest(source.name):
                self.assertIn(f'{source.name} -o {source.stem}.lock', lock)
                if 'setuptools' in source.read_text(encoding='utf-8'):
                    self.assertRegex(lock, r'(?m)^setuptools==')

    def test_dependabot_is_handed_the_included_requirement_files(self):
        # #462: it passes an included .txt file on only when the watched folder itself holds
        # a .txt file, and one whose lines are not requirements, comments or includes is dropped.
        folder = ROOT / '.github' / 'requirements'
        included = [
            line
            for source in folder.glob('*.in')
            for line in source.read_text(encoding='utf-8').splitlines()
            if line.startswith('-r ') and line.endswith('.txt')
        ]
        self.assertTrue(included)
        anchor = folder / 'dependabot-anchor.txt'
        self.assertTrue(anchor.is_file())
        for line in anchor.read_text(encoding='utf-8').splitlines():
            self.assertTrue(not line.strip() or line.startswith('#'), line)

    def test_ci_installs_only_the_locks_from_that_folder(self):
        for path in sorted(WORKFLOWS.glob('*.yml')):
            text = path.read_text(encoding='utf-8')
            for name in re.findall(r'\.github/requirements/(\S+)', text):
                with self.subTest(f'{path.name}: {name}'):
                    self.assertTrue(name.endswith('.lock'))
                    self.assertTrue((ROOT / '.github' / 'requirements' / name).is_file())

    def test_each_lock_pins_what_its_sources_name(self):
        folder = ROOT / '.github' / 'requirements'
        sources = sorted(folder.glob('*.in'))
        self.assertEqual([p.stem for p in sources], ['coverage', 'docs', 'lint', 'test'])
        for source in sources:
            lock = source.with_suffix('.lock').read_text(encoding='utf-8').lower()
            pins = list(source_pins(source))
            self.assertTrue(pins)
            for name, version in pins:
                if '>' in version:
                    continue
                with self.subTest(f'{source.name}: {name}=={version}'):
                    self.assertRegex(lock, rf'(?m)^{re.escape(name)}=={re.escape(version)}[ ;]')

    def test_the_benchmark_matrix_uses_the_benchmark_pins(self):
        matrix = json.loads((ROOT / 'asv.conf.json').read_text(encoding='utf-8'))['matrix']
        pins = dict(source_pins(ROOT / 'benchmarks' / 'requirements.txt'))
        for name, versions in matrix.items():
            with self.subTest(name):
                self.assertEqual(versions, [pins[name]])


if __name__ == '__main__':
    unittest.main()
