# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_status_matrix_wiring test modules (Status matrix wiring)."""

import json
from pathlib import Path
import tempfile
import unittest
from flahax.batch_request import BatchOptions, run_batch


ACID = ['HNO3:0.65:1.3']


WELL = dict(
    id='station-104',
    measured_ph=7.8,
    mg_per_litre=dict(
        Ca=244, Mg=100.8, K=44.2, Na=680, Cl=1280.4, S=241.43, N_NO3=3.474, HCO3=196.9
    ),
)


def batch(**options):
    base = dict(water='ro', formula='Tomato (Howard Resh)', acid=ACID, ratio=100)
    base.update(options)
    return run_batch(BatchOptions(**base))


def codes(summary, cell):
    cells = summary['matrix']['cells']
    found = cells[cell] if cell in cells else summary['matrix'][cell]
    return [f['code'] for f in found['findings']]


if __name__ == '__main__':
    unittest.main()


class RecipeVerdictCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = batch()
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)

    def exact_targets(self):
        """The recipe's own achieved nutrients as targets: every target is met by construction."""
        achieved = {
            r['symbol']: r['final'] for r in self.base['formulation']['rows'] if r['target']
        }
        path = Path(self.folder.name) / 'exact.json'
        path.write_text(json.dumps(achieved), encoding='utf-8')
        return str(path)
