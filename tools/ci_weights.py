#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Rebuild the CI shard weights from the job logs of one run.

Each ``--platform`` takes the logs of every shard of one platform, as
``gh api repos/OWNER/REPO/actions/jobs/JOB_ID/logs`` returns them. Times are averaged over the
platforms, and every discovered test must have been measured on each of them, so a partial run
cannot replace the weights. Tests added after the run are named with ``--unmeasured`` and keep
the runner's default weight.
"""

import argparse
import json
from pathlib import Path
import re

from tools.ci_parallel import SPLIT_ABOVE, collect, flatten

# The line ci_parallel prints when one group of tests finishes.
GROUP = re.compile(r'(tests\.[\w.]+): (\d+) tests, ([\d.]+)s, passed=True\b')


def _class(test_id):
    return test_id.rsplit('.', 1)[0]


def times(text, inventory):
    """Seconds for each test of the passed groups in one log. A group's time is shared evenly
    among its tests.
    """
    measured = {}
    for first, count, seconds in GROUP.findall(text):
        count = int(count)
        members = [first]
        # A longer group is a whole class, or a whole module when it has module fixtures.
        for prefix in (_class(first), _class(_class(first))):
            if len(members) == count:
                break
            members = [t for t in inventory if t.startswith(prefix + '.')]
        if first not in inventory or len(members) != count:
            raise ValueError(f'log group {first} ({count} tests) does not match the inventory')
        measured.update(dict.fromkeys(members, float(seconds) / count))
    return measured


def platform_times(paths, inventory, unmeasured=()):
    """The times of every test on one platform, from the logs of all its shards. Tests whose
    id starts with an ``unmeasured`` prefix ending in a dot may be absent.
    """
    measured = {}
    for path in paths:
        found = times(Path(path).read_text(encoding='utf-8', errors='replace'), inventory)
        if measured.keys() & found.keys():
            raise ValueError(f'{path} measures a test twice on one platform')
        measured.update(found)
    missing = sorted(
        t
        for t in set(inventory) - measured.keys()
        if not any(t.startswith(prefix) for prefix in unmeasured if prefix.endswith('.'))
    )
    if missing:
        raise ValueError(f'{len(missing)} tests not measured, first: {missing[0]}')
    return measured


def weights(platforms):
    """Class weights averaged over the platforms, with each test listed for the classes the
    runner splits.
    """
    mean = {t: sum(p[t] for p in platforms) / len(platforms) for t in platforms[0]}
    classes = {}
    for test_id, seconds in mean.items():
        classes[_class(test_id)] = classes.get(_class(test_id), 0.0) + seconds
    result = {name: round(seconds, 2) for name, seconds in classes.items()}
    for test_id, seconds in mean.items():
        if classes[_class(test_id)] > SPLIT_ABOVE:
            result[test_id] = round(seconds, 2)
    return dict(sorted(result.items()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', action='append', nargs='+', required=True, metavar='LOG')
    parser.add_argument(
        '--output', type=Path, default=Path(__file__).with_name('ci_test_weights.json')
    )
    parser.add_argument(
        '--unmeasured',
        action='append',
        default=[],
        metavar='PREFIX',
        help='tests newer than the run, as a module or class id ending in a dot',
    )
    args = parser.parse_args(argv)
    inventory = [case.id() for case in flatten(collect())]
    platforms = [platform_times(paths, inventory, args.unmeasured) for paths in args.platform]
    result = weights(platforms)
    args.output.write_bytes((json.dumps(result, indent=2) + '\n').encode())
    print(f'{len(result)} weights written to {args.output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
