# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_mix_cli test modules (Interactive flahax mix)."""

import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from flahax.mix_cli import WATER_IONS, main
from flahax import __version__
from tests.test_output_consistency import ANSWERS


FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'mix'


SPEC = ['20', '20', '20', '', '', '1']  # tanks A, B, acid; ratio; temperature; fill


RO = ['1', '']  # RO water; no limits


TOMATO = ['1', 'tomato (howard']  # a packaged formula, searched


TOMATO_KEYS = ['N_NO3', 'P', 'K', 'Mg', 'Ca', 'S', 'B', 'Fe', 'Zn', 'Cu', 'Mo', 'Mn']


CATALOGUE = ['1', '']  # whole catalogue; add nothing


NITRIC = ['1', '2', 'HNO3', '60', '1', '1.37', '', 'Nitric acid 60%', '1', 'my reagents']


END = ['', '1', '']  # pH 5.8; depth 1; session name


def water(name, values, *, units='1', alkalinity='1', micro='1', ph='7.5', share='', limits=''):
    """A new analysis: ``values`` maps lab ion names to one answer or a
    list of answers (Enter = not measured).
    """
    answers = ['2', name, units, alkalinity] + ([micro] if units != '1' else []) + [ph]
    for ion in WATER_IONS:
        entry = values.get(ion, '')
        answers += [entry] if isinstance(entry, str) else list(entry)
    return answers + [share, limits]


def changed_tomato(**values):
    return ['2', 'tomato (howard'] + [values.get(k, '') for k in TOMATO_KEYS] + ['']


BALANCED = {
    'Ca': '60.12',
    'NO3': '62.0049',
    'Alk': '100',
}  # 3 meq/L each side (alkalinity as CaCO3)


class Script:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)


def field_test_transcript(*, with_summary=False):
    """Every prompt and line of the 2026-10-23 field-test session (line
    mode), temp folder and version hidden.
    """
    with tempfile.TemporaryDirectory() as tmp:
        answers, lines = list(ANSWERS), []

        def ask(prompt):
            lines.append('? ' + prompt)
            return answers.pop(0)

        with mock.patch.dict(os.environ, {'FLAHAX_HOME': str(Path(tmp) / 'home')}):
            main(
                ['--output', str(Path(tmp) / 'out')],
                ask=ask,
                say=lambda *a: lines.append(' '.join(map(str, a))),
            )
        summary = json.loads((Path(tmp) / 'out/summary.json').read_text(encoding='utf-8'))
    # Paths under the temporary folder use "/" so the transcript is the
    # same on every system.
    masked = [line.replace(tmp, '<TMP>').replace(__version__, '<VERSION>') for line in lines]
    masked = [line.replace('\\', '/') if '<TMP>' in line else line for line in masked]
    text = '\n'.join(masked) + '\n'
    return (text, summary) if with_summary else text


class TtyStream(io.StringIO):
    def isatty(self):
        return True


GOOD_SESSION = {
    'spec': {
        'tank_litres': {'A': 100.0, 'B': 100.0, 'acid': 10.0},
        'ratio': 100.0,
        'temperature_c': 25.0,
        'mode': 'fill',
        'irrigation_litres': None,
    },
    'water': 'ro',
    'water_share': 100.0,
    'limits': {},
    'formula': 'Tomato (Howard Resh)',
    'formula_title': 'Tomato (Howard Resh)',
    'store': 'catalogue',
    'acids': [],
    'reagent_store': 'catalogue',
    'ph': 6.0,
    'depth': 1,
}


if __name__ == '__main__':
    unittest.main()


class MixCliCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / 'home'
        patcher = mock.patch.dict(os.environ, {'FLAHAX_HOME': str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_mix(self, answers, *argv):
        lines, script = [], Script(answers)
        code = main(
            list(argv), ask=script, say=lambda *a: lines.append(' '.join(str(x) for x in a))
        )
        return code, lines, script

    def full(self, *, water_answers=RO, formula=TOMATO, out='out'):
        target = Path(self.tmp.name) / out
        code, lines, _ = self.run_mix(
            SPEC + water_answers + formula + CATALOGUE + NITRIC + END, '--output', str(target)
        )
        return code, lines, target
