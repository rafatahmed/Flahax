# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The Arabic grower pages stay in step with their English sources.

Unit tests exercise the drift logic on strings and temporary files;
the site tests run it over docs/site/ar. The last two site tests are
the merge gate: no draft page and nothing pending.
"""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tools import arabic_docs as ad

SITE = ad.SITE
AR = SITE / 'ar'

# English docnames whose Arabic page is not written yet. Empty at merge.
PENDING = set()


def _page(status='reviewed', source='start/install', sha='abc', notice=False, body=''):
    lines = ['---', 'ar-source: ' + source, 'ar-status: ' + status]
    if sha:
        lines.append('ar-source-sha256: ' + sha)
    lines += ['---', '', '<div dir="rtl" lang="ar">', '']
    if notice:
        lines += [ad.DRAFT_NOTICE, '']
    lines += [body, '', '</div>', '']
    return '\n'.join(lines)


class ArabicToolTests(unittest.TestCase):
    def test_hash_ignores_line_endings(self):
        self.assertEqual(ad.normalized_sha256('a\r\nb'), ad.normalized_sha256('a\nb'))
        self.assertEqual(ad.normalized_sha256('a\rb'), ad.normalized_sha256('a\nb'))

    def test_inline_span_survives_arabic_punctuation(self):
        self.assertEqual(ad.inline_spans('شغّل `flahax mix`، ثم'), ['flahax mix'])

    def test_inline_spans_skip_fences_and_link_text(self):
        text = '```\n`x`\n```\n[`link`](a.md) and `real`'
        self.assertEqual(ad.inline_spans(text), ['real'])

    def test_fenced_blocks_must_match_both_ways(self):
        block = 'x\n```bash\nflahax mix\n```\ny'
        self.assertEqual(ad.compare(block, block), [])
        self.assertTrue(ad.compare('x', block))
        self.assertTrue(ad.compare(block, 'x'))

    def test_arabic_may_add_inline_spans(self):
        self.assertEqual(ad.compare('run `a`', 'شغّل `a` و `b`'), [])
        self.assertTrue(ad.compare('run `a` `b`', 'شغّل `a`'))

    def test_every_english_number_must_appear(self):
        self.assertEqual(ad.compare('wait 10 minutes', 'انتظر 10 دقائق'), [])
        problems = ad.compare('wait 10 minutes', 'انتظر ١٠ دقائق')
        self.assertEqual(len(problems), 1)
        self.assertIn('10', problems[0])
        self.assertEqual(ad.numbers('a 0.7.3 and 12'), {'0.7.3', '12'})

    def test_exemption_names_the_literal(self):
        arabic = 'انتظر\n<!-- ar-literal-exempt: 0.7.3 | version dated quickly -->'
        self.assertTrue(ad.compare('version 0.7.3', 'انتظر'))
        self.assertEqual(ad.compare('version 0.7.3', arabic), [])
        self.assertEqual(ad.exemptions(arabic), {'0.7.3'})
        self.assertEqual(ad.compare('run `old`', 'x\n<!-- ar-literal-exempt: old | gone -->'), [])

    def test_fenced_block_rejects_arabic_letters_and_arabic_indic_digits(self):
        for bad in ('flahax مزج', 'flahax 10 ١٠'):
            text = '```\n' + bad + '\n```'
            self.assertTrue([p for p in ad.compare(text, text) if 'inside a code' in p], bad)

    def test_mermaid_labels_may_be_translated(self):
        english = '```{mermaid}\nflowchart LR\n    A[Tank A] --> B[Water]\n```'
        arabic = '```{mermaid}\nflowchart LR\n    A[الخزان A] --> B[الماء]\n```'
        self.assertEqual(ad.compare(english, arabic), [])
        self.assertEqual(ad.fenced_blocks(arabic), [])
        bash = '```bash\nflahax mix\n```'
        self.assertTrue(ad.compare(english + '\n' + bash, arabic))

    def test_front_matter(self):
        self.assertEqual(
            ad.front_matter('---\r\na: 1\r\nb: x: y\r\n---\r\nbody'), {'a': '1', 'b': 'x: y'}
        )
        self.assertEqual(ad.front_matter('no block'), {})

    def test_front_matter_skips_lines_without_a_colon(self):
        self.assertEqual(ad.front_matter('---\nplain line\na: 1\n---\nbody'), {'a': '1'})

    def test_unclosed_front_matter_is_body(self):
        text = '---\na: 1\nbody'
        self.assertEqual(ad.front_matter(text), {})
        self.assertEqual(ad._body(text), text)

    def test_unclosed_fence_still_counts_as_a_block(self):
        self.assertEqual(ad.fenced_blocks('x\n```bash\nflahax mix  \n'), ['flahax mix\n'])

    def test_status_rules(self):
        def problems(**kw):
            return ad._status_problems(ad.front_matter(_page(**kw)), _page(**kw))

        self.assertEqual(problems(status='reviewed'), [])
        self.assertEqual(problems(status='draft', sha='', notice=True), [])
        self.assertTrue(problems(status='reviewed', sha=''))
        self.assertTrue(problems(status='draft', sha='abc', notice=True))
        self.assertTrue(problems(status='draft', sha='', notice=False))
        self.assertTrue(problems(status='reviewed', notice=True))
        self.assertTrue(problems(status='odd'))


class ArabicFixtureTests(unittest.TestCase):
    """check_page, page_status, stamp and diff on a throwaway site."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Path(self.tmp.name)
        (self.site / 'start').mkdir()
        (self.site / 'ar').mkdir()
        self.english = self.site / 'start' / 'install.md'
        self.english.write_bytes(b'# Install\r\n\r\nRun `pip` for 10 s.\r\n')
        self.arabic = self.site / 'ar' / 'install.md'

    def _write(self, **kw):
        self.arabic.write_bytes(_page(body='شغّل `pip` لمدة 10 ثوان.', **kw).encode('utf-8'))

    def test_draft_then_stamp_then_stale(self):
        self._write(status='draft', sha='', notice=True)
        self.assertEqual(ad.check_page(self.english, self.arabic), [])
        self.assertEqual(ad.page_status(self.arabic, self.site), 'draft')
        ad.stamp_file(self.arabic, self.site)
        raw = self.arabic.read_bytes()
        self.assertNotIn(b'\r', raw)
        self.assertNotIn(ad.DRAFT_NOTICE.encode('utf-8'), raw)
        self.assertEqual(ad.check_page(self.english, self.arabic), [])
        self.assertEqual(ad.page_status(self.arabic, self.site), 'reviewed')
        self.english.write_bytes(b'# Install\n\nRun `pip` for 10 s now.\n')
        self.assertEqual(ad.page_status(self.arabic, self.site), 'stale')
        self.assertTrue(ad.check_page(self.english, self.arabic))

    def test_crlf_checkout_keeps_the_hash(self):
        self._write(status='draft', sha='', notice=True)
        ad.stamp_file(self.arabic, self.site)
        self.english.write_bytes(self.english.read_bytes().replace(b'\r\n', b'\n'))
        self.assertEqual(ad.page_status(self.arabic, self.site), 'reviewed')

    def test_source_none_is_exempt_from_the_hash(self):
        page = self.site / 'ar' / 'glossary.md'
        page.write_bytes(_page(source='none', sha='', notice=True, status='draft').encode('utf-8'))
        self.assertEqual(ad.check_page(None, page), [])
        ad.stamp_file(page, self.site)
        self.assertEqual(ad.check_page(None, page), [])
        self.assertEqual(ad.page_status(page, self.site), 'reviewed')
        self.assertNotIn('ar-source-sha256', ad.front_matter(page.read_bytes().decode('utf-8')))

    def test_missing_page(self):
        self.assertEqual(ad.page_status(self.site / 'ar' / 'nope.md', self.site), 'missing')

    def test_reviewed_page_with_missing_english_is_stale(self):
        self._write(status='reviewed')
        self.english.unlink()
        self.assertEqual(ad.page_status(self.arabic, self.site), 'stale')

    def test_check_page_without_english_needs_source_none(self):
        self._write(status='draft', sha='', notice=True)
        self.assertEqual(
            ad.check_page(None, self.arabic), ['ar-source must name an English page or none']
        )

    def test_stamp_needs_front_matter(self):
        self.arabic.write_bytes('بلا ترويسة\n'.encode('utf-8'))
        with self.assertRaises(ValueError):
            ad.stamp_file(self.arabic, self.site)
        self.assertEqual(self.arabic.read_bytes(), 'بلا ترويسة\n'.encode('utf-8'))

    def test_pages_are_the_nine_in_scope(self):
        self.assertEqual(len(ad.PAGES), 9)
        for english in ad.PAGES:
            self.assertTrue((SITE / (english + '.md')).is_file(), english)


def _git(root, *args):
    """Run git in a throwaway repository, ignoring the user's git configuration."""
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    subprocess.run(
        ['git', '-c', 'user.name=test', '-c', 'user.email=test@example.invalid', *args],
        cwd=root,
        env=env,
        check=True,
        capture_output=True,
    )


class ArabicCommandTests(unittest.TestCase):
    """main, status, diff and stamp on a throwaway repository; ROOT and
    SITE are patched so nothing is written under the real docs/site/ar.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.site = self.root / 'docs' / 'site'
        (self.site / 'start').mkdir(parents=True)
        (self.site / 'ar').mkdir()
        self.english = self.site / 'start' / 'install.md'
        self.english.write_bytes(b'# Install\n\nRun `pip` for 10 s.\n')
        self.arabic = self.site / 'ar' / 'install.md'
        self.arabic.write_bytes(
            _page(status='draft', sha='', notice=True, body='شغّل `pip` لمدة 10 ثوان.').encode(
                'utf-8'
            )
        )
        self.glossary = self.site / 'ar' / 'glossary.md'
        self.glossary.write_bytes(
            _page(source='none', status='draft', sha='', notice=True).encode('utf-8')
        )
        for name, value in (('ROOT', self.root), ('SITE', self.site)):
            patcher = mock.patch.object(ad, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ad.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_status_lists_every_page_and_extra_arabic_pages(self):
        code, out, err = self.run_main('status')
        self.assertEqual((code, err), (0, ''))
        rows = [line.split() for line in out.splitlines()]
        self.assertIn(['draft', 'start/install'], rows)
        self.assertIn(['missing', 'grower/inputs'], rows)
        self.assertIn(['draft', 'ar/glossary'], rows)
        self.assertEqual(len(rows), len(ad.PAGES) + 1)

    def test_stamp_by_english_docname(self):
        code, out, err = self.run_main('stamp', 'start/install')
        self.assertEqual((code, out, err), (0, 'stamped docs/site/ar/install.md\n', ''))
        self.assertEqual(ad.page_status(self.arabic, self.site), 'reviewed')

    def test_unknown_page_returns_2(self):
        for command in ('diff', 'stamp'):
            code, out, err = self.run_main(command, 'ar/nope')
            self.assertEqual((code, out), (2, ''))
            self.assertIn('no Arabic page for ar/nope', err)

    def test_no_or_wrong_arguments_print_usage(self):
        for argv in ((), ('status', 'extra'), ('diff',), ('other', 'x')):
            code, out, err = self.run_main(*argv)
            self.assertEqual((code, out), (2, ''), argv)
            self.assertIn('usage: arabic_docs.py', err)

    def test_diff_on_a_source_none_page(self):
        code, out, _ = self.run_main('diff', 'ar/glossary')
        self.assertEqual((code, out), (0, 'no English source\n'))

    @unittest.skipUnless(shutil.which('git'), 'git is needed for diff')
    def test_diff_against_the_last_arabic_commit(self):
        _git(self.root, 'init', '-q')
        code, out, _ = self.run_main('diff', 'start/install')
        self.assertEqual(
            (code, out), (0, 'the Arabic page has no commit yet; nothing to compare\n')
        )
        _git(self.root, 'add', '-A')
        _git(self.root, 'commit', '-q', '-m', 'pages')
        code, out, _ = self.run_main('diff', 'start/install')
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith('no English change since '), out)
        self.english.write_bytes(b'# Install\n\nRun `pip` for 20 s.\n')
        code, out, _ = self.run_main('diff', 'start/install')
        self.assertEqual(code, 0)
        self.assertIn('+Run `pip` for 20 s.', out)
        self.assertIn('-Run `pip` for 10 s.', out)

    def test_module_runs_as_a_script(self):
        result = subprocess.run(
            [sys.executable, '-m', 'tools.arabic_docs'],
            cwd=Path(ad.__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn('usage: arabic_docs.py', result.stderr)


class ArabicSiteTests(unittest.TestCase):
    @staticmethod
    def arabic_pages():
        return sorted(AR.glob('*.md')) if AR.is_dir() else []

    def test_every_in_scope_page_has_arabic_or_is_pending(self):
        self.assertLessEqual(PENDING, set(ad.PAGES))
        for english, arabic in ad.PAGES.items():
            exists = (SITE / (arabic + '.md')).is_file()
            self.assertFalse(
                exists and english in PENDING, english + ' is both written and pending'
            )
            self.assertTrue(
                exists or english in PENDING, english + ' has no Arabic page and is not pending'
            )

    def test_arabic_pages_name_existing_sources(self):
        for page in self.arabic_pages():
            source = ad.front_matter(page.read_bytes().decode('utf-8')).get('ar-source')
            if source == 'none':
                continue
            self.assertTrue(
                source and (SITE / (source + '.md')).is_file(),
                page.name + ' names a missing source',
            )

    def test_every_page_passes_the_drift_check(self):
        listed = []
        for page in self.arabic_pages():
            english = ad._english_of(page)
            self.assertEqual(ad.check_page(english, page), [], page.name)
            listed += sorted(ad.exemptions(page.read_bytes().decode('utf-8')))
        if listed:
            print('ar-literal-exempt in use:', ', '.join(listed))

    def test_reviewed_hash_matches_current_english(self):
        for page in self.arabic_pages():
            self.assertNotEqual(ad.page_status(page), 'stale', page.name)

    def test_pages_have_the_rtl_wrapper(self):
        for page in self.arabic_pages():
            text = page.read_bytes().decode('utf-8')
            self.assertIn('<div dir="rtl" lang="ar">', text, page.name)
            self.assertIn('</div>', text, page.name)

    def test_no_draft_pages(self):
        drafts = [p.name for p in self.arabic_pages() if ad.page_status(p) == 'draft']
        self.assertEqual(drafts, [], 'draft pages cannot merge')

    def test_nothing_pending(self):
        self.assertEqual(sorted(PENDING), [], 'pages are still pending')


if __name__ == '__main__':
    unittest.main()
