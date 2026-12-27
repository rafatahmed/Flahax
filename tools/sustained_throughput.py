#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Compare fresh and reused processes on the #590 matrix (#591)."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import ExitStack
import json
import multiprocessing
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from flahax.progress import reporting
from tools import workload_growth as growth
from tools.search_history import _revision, distribution


def _memory():
    if sys.platform == 'win32':
        peak, current = growth._windows_memory()
    else:
        pages = int(Path('/proc/self/statm').read_text().split()[1])
        current = pages * os.sysconf('SC_PAGE_SIZE')
        peak = growth._peak()
    return dict(resident_bytes=current, peak_bytes=peak)


def _control(case):
    events = []
    # Counting patches live only in the coordinator, before spawn.
    with reporting(lambda *event: events.append(event)):
        reference = growth._reference(case)
    return dict(
        status=reference['status'],
        digest=reference['digest'],
        progress=growth._digest(events),
        events=len(events),
    )


def _request(name, case, expected):
    events = []
    start = perf_counter()
    try:
        with reporting(lambda *event: events.append(event)):
            result = growth.run(case)
    except Exception as exc:
        row = dict(error=type(exc).__name__, verified=False)
    else:
        elapsed = perf_counter() - start
        matches = growth._digest(result) == expected['digest']
        del result
        same = growth._digest(events) == expected['progress']
        row = dict(
            service_s=elapsed, result_match=matches, progress_match=same, verified=matches and same
        )
    row.update(case=name, pid=os.getpid(), events=len(events))
    events.clear()
    return dict(row, **_memory())


def _pool():
    # One process per slot lets us warm every worker explicitly.
    return ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context('spawn'))


def _measure(sequence, cases, controls, workers):
    warmup = []
    rows = [None] * len(sequence)

    def submit(pool, name):
        return pool.submit(_request, name, cases[name], controls[name])

    def receive(index, sent, future):
        row = future.result()
        now = perf_counter()
        row.update(index=index, latency_s=now - sent, finished_s=now - start)
        rows[index] = row

    with ExitStack() as stack:
        pools = [stack.enter_context(_pool()) for _ in range(workers)]
        for name in controls:
            pending = [submit(pool, name) for pool in pools]
            warmup.extend(f.result() for f in pending)
        if any(not row['verified'] for row in warmup):
            raise ValueError('Warm-up did not match sequential control')
        start = perf_counter()
        if not pools:
            for index, name in enumerate(sequence):
                sent = perf_counter()
                with _pool() as pool:
                    receive(index, sent, submit(pool, name))
        else:
            # At most one outstanding request per slot. Dispatch the
            # next input in sequence when any process becomes free.
            active = {}
            available = pools.copy()
            index = 0
            while active or index < len(sequence):
                while available and index < len(sequence):
                    pool = available.pop()
                    sent = perf_counter()
                    active[submit(pool, sequence[index])] = (pool, index, sent)
                    index += 1
                done, _ = wait(active, return_when=FIRST_COMPLETED)
                for future in done:
                    pool, i, sent = active.pop(future)
                    receive(i, sent, future)
                    available.append(pool)
        wall = perf_counter() - start
    failures = sum(not row['verified'] for row in rows)
    return dict(
        workers=workers or 1,
        warmup=warmup,
        requests=rows,
        elapsed_s=wall,
        verified_per_s=(len(rows) - failures) / wall,
        latency=distribution([row['latency_s'] for row in rows]),
        failures=failures,
    )


def compare(names, requests, workers):
    if type(workers) is not int or not 2 <= workers <= 8:
        raise ValueError('Choose 2 to 8 processes')
    if type(requests) is not int or requests < max(len(names), workers) or not names:
        raise ValueError('Supply enough requests for every case and worker')
    matrix = growth.cases()
    sequence = [names[i % len(names)] for i in range(requests)]
    cases = {name: matrix[name] for name in dict.fromkeys(names)}
    with TemporaryDirectory() as folder:
        for name, case in cases.items():
            if case.get('reject'):
                raise ValueError('Choose successful #590 cases')
            if 'products' in case:
                path = Path(folder) / f'{name}.json'
                path.write_text(json.dumps(case.pop('products')), encoding='utf-8')
                case['batch']['products'] = str(path)
        controls = {name: _control(case) for name, case in cases.items()}
        runs = {}
        for mode, count in [('isolated', 0), ('serial', 1), ('parallel', workers)]:
            runs[mode] = _measure(sequence, cases, controls, count)
            print(
                mode,
                runs[mode]['verified_per_s'],
                'verified/s, failures',
                runs[mode]['failures'],
                flush=True,
            )
    return dict(sequence=sequence, controls=controls, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--case', action='append', choices=list(growth.cases()), help='repeat to build a cycle'
    )
    parser.add_argument('--requests', type=int, required=True)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if sys.platform not in ('win32', 'linux') or args.output.exists():
        parser.error('Use Windows or Linux and a new output path')
    revision = _revision()
    report = compare(args.case or ['batch-1'], args.requests, args.workers)
    if revision != _revision():
        raise ValueError('Revision changed')
    report.update(
        revision=revision,
        python=sys.version,
        platform=platform.platform(),
        processor=platform.processor(),
        cpus=os.cpu_count(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as out:
        json.dump(report, out, indent=2, allow_nan=False)
    if any(row['failures'] for row in report['runs'].values()):
        raise SystemExit('Unverified requests in report')


if __name__ == '__main__':
    main()
