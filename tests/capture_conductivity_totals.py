# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Record the final totals of every packaged formula for the conductivity page figures.

Runs each packaged formula as a batch (reverse-osmosis water, 10,000 L, pH 5.8, automatic acid
selection) and keeps what its conductivity calculation received. Takes several minutes of CPU.

    python tests/capture_conductivity_totals.py [workers]
"""

import contextlib
import io
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/conductivity/packaged_formula_totals.json'
ARGS = ['--water', 'ro', '--ph', '5.8', '--volume', '10000']


def capture(name):
    """The totals and pH of the batch's final conductivity calculation."""
    from flahax import batch_cli, batch_summary

    calls = []
    original = batch_summary.calculate_ec_from_totals

    def recording(totals, **kwargs):
        result = original(totals, **kwargs)
        calls.append((dict(totals), kwargs['ph'], list(result.ec25_range_ms_cm)))
        return result

    batch_summary.calculate_ec_from_totals = recording
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'out'
        with contextlib.redirect_stdout(io.StringIO()):
            batch_cli.main(['--formula', name, *ARGS, '--output', str(output)])
        summary = json.loads((output / 'summary.json').read_text(encoding='utf-8'))
    final = summary['ec']['ec25_range_ms_cm']
    totals, ph, _ = next(call for call in reversed(calls) if call[2] == final)
    return {'formula': name, 'ph': ph, 'totals_mol_per_kgw': totals, 'ec25_range_ms_cm': final}


def main(workers):
    from flahax import __version__

    library = json.loads((ROOT / 'src/flahax/data/library.json').read_text(encoding='utf-8'))
    names = [formula['name'] for formula in library['formulas']]
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(capture, names))
    record = {
        'flahax_version': __version__,
        'command': 'flahax batch --formula NAME ' + ' '.join(ARGS),
        'formulas': rows,
    }
    FIXTURE.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
