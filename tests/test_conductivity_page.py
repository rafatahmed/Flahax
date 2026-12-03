# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The figures on the conductivity page follow from the packaged formulas' recorded totals."""

import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from flahax import irrigation_ec, load_library

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / 'tests/fixtures/conductivity/packaged_formula_totals.json'
PHOSPHATE = ('H2PO4-', 'HPO4-2')


def calculate(row):
    return irrigation_ec.calculate_ec_from_totals(
        row['totals_mol_per_kgw'],
        solution_id='batch',
        ph_mode='supplied',
        ph=row['ph'],
        phase_policy='dissolved',
    )


def width(result):
    low, high = result.ec25_range_ms_cm
    return high - low


def bounded(result, phosphate):
    return sum(
        irrigation_ec.LAMBDA_MAX_PER_CHARGE * abs(s['charge']) * s['molal']
        for s in result.missing_species
        if (s['name'] in PHOSPHATE) == phosphate
    )


class ConductivityPageTests(unittest.TestCase):
    def test_width_figures_match_the_packaged_formulas(self):
        record = json.loads(RECORD.read_text(encoding='utf-8'))
        rows = record['formulas']
        self.assertEqual(
            [row['formula'] for row in rows], [f['name'] for f in load_library()['formulas']]
        )
        now = [calculate(row) for row in rows]
        earlier_bound = {name: irrigation_ec.LAMBDA_MAX_PER_CHARGE for name in PHOSPHATE}
        with patch.dict(irrigation_ec.PHOSPHATE_LIMITING_PER_CHARGE, earlier_bound):
            before = [calculate(row) for row in rows]
        for row, result in zip(rows, now):
            for recorded, value in zip(row['ec25_range_ms_cm'], result.ec25_range_ms_cm):
                self.assertAlmostEqual(recorded, value, places=9)

        def span(values, spec):
            return f'{min(values):{spec}} to {max(values):{spec}}'

        cucumber = next(i for i, row in enumerate(rows) if row['formula'].startswith('Cucumber'))
        low, high = now[cucumber].ec25_range_ms_cm
        limit = now[cucumber].audit['phosphate_fit_max_ionic_strength']
        expected = (
            f'the range is {span([100 * width(r) / r.ec25_range_ms_cm[0] for r in now], ".1f")} %'
            ' of its low end',
            f'ionic strength ({span([r.ionic_strength for r in now], ".4f")} mol/kg)',
            f'above the fit\'s limit ({limit:.4f})',
            'they set '
            f'{span([100 * bounded(r, True) / width(r) for r in before], ".0f")} % of the width',
            'narrowed every packaged formula\'s range by '
            f'{span([100 * (1 - width(n) / width(b)) for n, b in zip(now, before)], ".0f")} %',
            f'from {before[cucumber].ec25_range_ms_cm[0]:.3f} to '
            f'{before[cucumber].ec25_range_ms_cm[1]:.3f} down to {low:.3f} to {high:.3f} mS/cm',
            f'together they add {span([bounded(r, False) for r in now], ".2f")} mS/cm to a range',
        )
        page = (ROOT / 'docs/site/developer/conductivity.md').read_text(encoding='utf-8')
        page = re.sub(r'\s+', ' ', page)
        for sentence in expected:
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, page)


if __name__ == '__main__':
    unittest.main()
