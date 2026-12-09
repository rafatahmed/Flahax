# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""A refinement along a binding cap must make real stationarity progress (#523)."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from flahax import joint_solver
from flahax.batch_cli import main


class RefineProgressTests(unittest.TestCase):
    def test_refinement_needs_a_ten_percent_decrease(self):
        self.assertEqual(joint_solver._REFINE_DECREASE, 0.9)

    def test_tomato_stage_two_on_ro_water_stops_refining_without_progress(self):
        # Accepting any strict decrease let 13 refinements hold the residual at 7.126e-3
        # (1,112 evaluations); one plain whole-mix step then reached 3.9e-7.
        formula = 'Tomato Stage.2 - first cluster (Howard Resh)'
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(temp) / 'batch'
            code = main(
                [
                    '--formula',
                    formula,
                    '--water',
                    'ro',
                    '--ph',
                    '5.8',
                    '--acid',
                    'HNO3:0.60:1.37',
                    '--output',
                    str(out),
                ]
            )
            summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(code, 0)
        self.assertEqual(summary['status'], 'ready')
        joint = summary['ph']['selected']['joint']
        self.assertEqual(joint['reason'], 'first_order_stationarity')
        self.assertLessEqual(joint['stationarityResidual'], 1e-7)
        self.assertLessEqual(joint['evaluations'], 300)


if __name__ == '__main__':
    unittest.main()
