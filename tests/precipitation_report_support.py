# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_precipitation_report test modules (Precipitation report)."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from flahax.batch_cli import main as batch


FORMULA = 'Lettuce 2 (Howard Resh)'


NITRIC = ('--acid', 'HNO3:0.6:1.37')


def run(*extra):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / 'out'
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            batch(['--formula', FORMULA, '--water', 'ro', *NITRIC, *extra, '--output', str(out)])
        return json.loads((out / 'summary.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()


class PrecipitationReportCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.default = run()
