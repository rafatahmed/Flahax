# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_ph_inputs test modules (pH inputs)."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from flahax.batch_cli import main as batch


FORMULA = 'Lettuce 2 (Howard Resh)'


ALKALINITY_MESSAGE = 'measure alkalinity (HCO3) of the water'


RANGE_REASON = "ionic strength above 0.1 mol/kg: outside the activity model's range"


WELL = dict(Ca=60, Mg=20, K=5, Na=30, Cl=40, S=20, N_NO3=3)


if __name__ == '__main__':
    unittest.main()


class PhInputCase(unittest.TestCase):
    def run_batch(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = batch(list(argv))
        return code, err.getvalue()

    def summary(self, water, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            args = ['--formula', FORMULA, '--output', str(Path(tmp) / 'out')]
            if water == 'ro':
                args += ['--water', 'ro']
            else:
                path = Path(tmp) / 'water.json'
                path.write_text(json.dumps(dict(id='w', measured_ph=7.8, **water)), 'utf-8')
                args += ['--water', str(path)]
            self.run_batch(*args)
            return json.loads((Path(tmp) / 'out' / 'summary.json').read_text('utf-8'))
