#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Measure source scans in a batch and two session round trips (#558).

Run in a dedicated process with the checkout's src on PYTHONPATH.
"""

import json
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from flahax import canonical_result
from flahax.batch_request import BatchOptions, run_batch
from flahax.mix_store import Store, migrate_session, session_inputs, verify_session
from tools import performance_budgets as budgets


def _measure(operation):
    original = canonical_result.package_sources
    scans = []

    def timed_sources():
        caller = sys._getframe(1).f_code.co_name
        start = perf_counter_ns()
        sources = original()
        duration = perf_counter_ns() - start
        scans.append(dict(caller=caller, files=len(sources), ns=duration))
        return sources

    with patch.object(canonical_result, 'package_sources', timed_sources):
        start = perf_counter_ns()
        result = operation()
        elapsed = perf_counter_ns() - start
    total = sum(scan['ns'] for scan in scans)
    if not scans:
        raise ValueError('No package source scans observed')
    return result, dict(
        elapsed_ns=elapsed,
        scan_count=len(scans),
        scan_ns=total,
        scan_percent=100 * total / elapsed,
        scans=scans,
    )


def _session(store, session, *, review):
    def round_trip():
        data = migrate_session(store, session) if review else session
        store.save('sessions', 'cucumber', data)
        saved = store.load('sessions', 'cucumber')
        verify_session(store, saved)
        return saved

    saved, sample = _measure(round_trip)
    if not saved.get('saved_state') or session_inputs(saved) != session_inputs(session):
        raise ValueError('Expected unchanged, versioned session answers')
    return sample


def profile(repeats=5):
    """Return individual samples after one excluded warm-up per path."""
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError('Expected a positive integer repeat count')
    fixtures = budgets.ROOT / 'tests' / 'fixtures' / 'grower'
    original = json.loads((fixtures / 'cucumber-session.json').read_text(encoding='utf-8'))
    session = original | {'reagent_store': 'catalogue'}
    certificate = json.loads((fixtures / 'hno3-65.json').read_text(encoding='utf-8'))
    results = []
    for _ in range(repeats + 1):
        options = BatchOptions(
            water='ro', formula=budgets.SEARCH_FORMULA, acid=[budgets.SEARCH_ACID]
        )
        summary, batch = _measure(lambda: run_batch(options))
        budgets._converged_joint(summary)
        with TemporaryDirectory() as root:
            store = Store(root)
            store.save('acids', 'hno3-65', certificate)
            fresh = _session(store, session_inputs(session), review=False)
            reviewed = _session(store, session, review=True)
        results.append(dict(batch=batch, fresh=fresh, reviewed=reviewed))
    return dict(
        python=platform.python_version(),
        platform=platform.platform(),
        source_sha256=summary['calculation_identity']['source_sha256'],
        samples=results[1:],
    )


if __name__ == '__main__':
    print(json.dumps(profile(), indent=2))
