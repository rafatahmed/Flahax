# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Drift checks between the Arabic grower pages and their English sources.

Each Arabic page under docs/site/ar carries front matter naming its
English source (ar-source), its review state (ar-status) and, once
reviewed, the SHA-256 of the English file (ar-source-sha256). This
module compares the two pages and reports problems; it never rewrites
Arabic prose.

Commands: ``status``, ``diff PAGE`` and ``stamp PAGE``.
"""

from pathlib import Path
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'docs' / 'site'

PAGES = {
    'start/install': 'ar/install',
    'start/first-batch': 'ar/first-batch',
    'start/choose-workflow': 'ar/choose-workflow',
    'grower/index': 'ar/grower-index',
    'grower/inputs': 'ar/inputs',
    'grower/run-a-batch': 'ar/run-a-batch',
    'grower/batch-sheet': 'ar/batch-sheet',
    'grower/mix-safely': 'ar/mix-safely',
    'explanation/scope-and-limits': 'ar/scope-and-limits',
}

DRAFT_NOTICE = 'هذه الصفحة مسودة قيد المراجعة.'

_FENCE = re.compile(r'^[ \t]*(`{3,}|~{3,})')
_LINK = re.compile(r'\[[^\]]*\]\([^)]*\)')
_SPAN = re.compile(r'(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)')
_NUMBER = re.compile(r'[0-9]+(?:\.[0-9]+)*')
_EXEMPT = re.compile(r'<!--\s*ar-literal-exempt:\s*([^|]*?)\s*\|[^>]*?-->')
_ARABIC_LETTERS = re.compile(
    '[؀-ٟ٪-ۯۺ-ۿݐ-ݿ'
    'ࢠ-ࣿﭐ-﷿ﹰ-﻿]'
)
_ARABIC_INDIC_DIGITS = re.compile('[٠-٩۰-۹]')


def _lf(text):
    return text.replace('\r\n', '\n').replace('\r', '\n')


def normalized_sha256(text):
    """SHA-256 of the text as UTF-8 with CRLF and CR turned into LF."""
    return hashlib.sha256(_lf(text).encode('utf-8')).hexdigest()


def _split_front_matter(text):
    """Return (front matter lines, body) for text with a leading block."""
    lines = _lf(text).split('\n')
    if not lines or lines[0].strip() != '---':
        return [], '\n'.join(lines)
    for i in range(1, len(lines)):
        if lines[i].strip() == '---':
            return lines[1:i], '\n'.join(lines[i + 1:])
    return [], '\n'.join(lines)


def front_matter(text):
    """The leading ``---`` block as a dict of ``key: value`` strings."""
    result = {}
    for line in _split_front_matter(text)[0]:
        key, sep, value = line.partition(':')
        if sep and key.strip():
            result[key.strip()] = value.strip()
    return result


def _body(text):
    return _split_front_matter(text)[1]


def _scan(text):
    """Split into (fenced blocks, text outside the fences).

    Each block is (info string, content); the info string is what
    follows the opening fence, such as ``bash`` or ``{mermaid}``.
    """
    blocks, outside, current, marker, info = [], [], None, None, ''
    for line in _lf(text).split('\n'):
        match = _FENCE.match(line)
        if current is None:
            if match:
                marker, current = match.group(1), []
                info = line.strip()[len(marker):].strip()
            else:
                outside.append(line)
        elif match and match.group(1)[0] == marker[0] \
                and len(match.group(1)) >= len(marker) \
                and line.strip() == match.group(1):
            blocks.append((info, '\n'.join(current)))
            current = None
        else:
            current.append(line.rstrip())
    if current is not None:
        blocks.append((info, '\n'.join(current)))
    return blocks, '\n'.join(outside)


def fenced_blocks(text):
    """Contents of every fenced code block, trailing blanks stripped.

    ``{mermaid}`` diagrams are left out: their labels are prose, written
    in Arabic on the Arabic page, so they are neither matched against
    the English nor checked for Arabic letters.
    """
    return [content for info, content in _scan(text)[0]
            if info.split(' ', 1)[0] != '{mermaid}']


def inline_spans(text):
    """Inline code spans outside fenced blocks and link text."""
    outside = _LINK.sub('', _scan(text)[1])
    return [m.group(2).strip() for m in _SPAN.finditer(outside)]


def numbers(text):
    """Every number written with Western digits, decimals included."""
    return set(_NUMBER.findall(text))


def exemptions(text):
    """Literals named in ar-literal-exempt comments."""
    return {m.group(1) for m in _EXEMPT.finditer(text) if m.group(1)}


def _literal_problems(english, arabic):
    exempt = exemptions(arabic)
    problems = []
    en_blocks = fenced_blocks(english)
    ar_blocks = fenced_blocks(arabic)
    for block in en_blocks:
        if block not in ar_blocks:
            problems.append(
                'code block missing from the Arabic page: ' + _short(block)
            )
    for block in ar_blocks:
        if block not in en_blocks:
            problems.append(
                'code block only in the Arabic page: ' + _short(block)
            )
    ar_spans = set(inline_spans(arabic))
    for span in inline_spans(english):
        if span not in ar_spans and span not in exempt:
            problems.append(
                'inline code missing from the Arabic page: ' + span
            )
    ar_numbers = numbers(arabic)
    for number in sorted(numbers(english)):
        if number not in ar_numbers and number not in exempt:
            problems.append('number missing from the Arabic page: ' + number)
    return problems


def _short(block):
    first = block.split('\n', 1)[0]
    return first if len(first) <= 60 else first[:57] + '...'


def compare(english, arabic):
    """Problem messages for an English page and its Arabic page."""
    problems = _literal_problems(_body(english), _body(arabic))
    for block in fenced_blocks(_body(arabic)):
        if _ARABIC_LETTERS.search(block):
            problems.append(
                'Arabic letters inside a code block: ' + _short(block)
            )
        if _ARABIC_INDIC_DIGITS.search(block):
            problems.append(
                'Arabic-Indic digits inside a code block: ' + _short(block)
            )
    return problems


def _status_problems(meta, arabic):
    status = meta.get('ar-status')
    has_hash = bool(meta.get('ar-source-sha256'))
    has_notice = DRAFT_NOTICE in arabic
    problems = []
    if status not in ('draft', 'reviewed'):
        problems.append('ar-status must be draft or reviewed')
    elif status == 'draft':
        if has_hash:
            problems.append('a draft page must not carry ar-source-sha256')
        if not has_notice:
            problems.append('a draft page must show the draft notice')
    else:
        if meta.get('ar-source') != 'none' and not has_hash:
            problems.append('a reviewed page needs ar-source-sha256')
        if has_notice:
            problems.append('a reviewed page must not show the draft notice')
    return problems


def _english_file(source, site):
    return Path(site) / (source + '.md')


def _read(path):
    return Path(path).read_bytes().decode('utf-8')


def page_status(arabic_path, site=SITE):
    """draft, reviewed, stale or missing for one Arabic page file."""
    arabic_path = Path(arabic_path)
    if not arabic_path.is_file():
        return 'missing'
    meta = front_matter(_read(arabic_path))
    if meta.get('ar-status') != 'reviewed':
        return 'draft'
    source = meta.get('ar-source', '')
    if source == 'none':
        return 'reviewed'
    english = _english_file(source, site)
    if not english.is_file():
        return 'stale'
    if meta.get('ar-source-sha256') != normalized_sha256(_read(english)):
        return 'stale'
    return 'reviewed'


def check_page(english_path, arabic_path):
    """Problems for one Arabic page; english_path is None for source none."""
    arabic = _read(arabic_path)
    meta = front_matter(arabic)
    problems = _status_problems(meta, arabic)
    if english_path is None:
        if meta.get('ar-source') != 'none':
            problems.append('ar-source must name an English page or none')
        return problems
    english = _read(english_path)
    problems += compare(english, arabic)
    recorded = meta.get('ar-source-sha256')
    if recorded and recorded != normalized_sha256(english):
        problems.append('English source changed since the page was reviewed')
    return problems


def _arabic_file(page, site=SITE):
    """Arabic page file for an English or Arabic docname."""
    docname = PAGES.get(page, page)
    return Path(site) / (docname + '.md')


def _english_of(arabic_path, site=SITE):
    source = front_matter(_read(arabic_path)).get('ar-source', '')
    if not source or source == 'none':
        return None
    return _english_file(source, site)


def stamp_file(arabic_path, site=SITE):
    """Mark a page reviewed, write the current hash, drop the notice."""
    arabic_path = Path(arabic_path)
    text = _read(arabic_path)
    english = _english_of(arabic_path, site)
    values = {'ar-status': 'reviewed'}
    if english is not None:
        values['ar-source-sha256'] = normalized_sha256(_read(english))
    lines = _lf(text).split('\n')
    if not lines or lines[0].strip() != '---':
        raise ValueError('page has no front matter')
    end = next(
        i for i in range(1, len(lines)) if lines[i].strip() == '---'
    )
    head = [
        line for line in lines[1:end]
        if line.partition(':')[0].strip() not in values
    ]
    head += [key + ': ' + value for key, value in values.items()]
    rest = [line for line in lines[end + 1:] if line.strip() != DRAFT_NOTICE]
    out = '\n'.join(['---'] + head + ['---'] + rest)
    with open(arabic_path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(out)


def _diff(arabic_path, site=SITE):
    english = _english_of(arabic_path, site)
    if english is None:
        return 'no English source'
    rel = Path(arabic_path).resolve().relative_to(ROOT).as_posix()
    commit = subprocess.run(
        ['git', 'log', '-1', '--format=%H', '--', rel],
        cwd=ROOT, capture_output=True, text=True, check=False,
    ).stdout.strip()
    if not commit:
        return 'the Arabic page has no commit yet; nothing to compare'
    result = subprocess.run(
        ['git', 'diff', commit, '--', english.resolve().relative_to(
            ROOT).as_posix()],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    return result.stdout or 'no English change since ' + commit[:8]


def _status_report(site=SITE):
    rows = []
    for en, ar in PAGES.items():
        rows.append((en, page_status(_arabic_file(ar, site), site)))
    extra = sorted(
        p.relative_to(site).with_suffix('').as_posix()
        for p in (Path(site) / 'ar').glob('*.md')
        if p.relative_to(site).with_suffix('').as_posix()
        not in PAGES.values()
    )
    for docname in extra:
        rows.append((docname, page_status(_arabic_file(docname, site), site)))
    return rows


def main(argv):
    """Command line: status, diff PAGE, stamp PAGE."""
    args = list(argv)
    command = args[0] if args else ''
    if command == 'status' and len(args) == 1:
        rows = _status_report()
        for name, state in rows:
            print(state.ljust(9), name)
        return 0
    if command in ('diff', 'stamp') and len(args) == 2:
        path = _arabic_file(args[1])
        if not path.is_file():
            print('no Arabic page for', args[1], file=sys.stderr)
            return 2
        if command == 'diff':
            print(_diff(path))
        else:
            stamp_file(path)
            print('stamped', path.relative_to(ROOT).as_posix())
        return 0
    print('usage: arabic_docs.py status | diff PAGE | stamp PAGE',
          file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
