#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Which release files still need uploading to PyPI (#424).

``guard`` publishes when the version is absent or only part of it is there. ``prune``
removes the built files PyPI already holds with the same SHA-256, so a re-run of a failed
publish job completes the release, and stops if a published file differs from the build.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request


def expected(version):
    """The two files every release uploads."""
    return (f'flahax-{version}-py3-none-any.whl', f'flahax-{version}.tar.gz')


def published(version, opener):
    """File name -> SHA-256 of what PyPI holds for ``version``; empty when it is absent."""
    try:
        with opener(f'https://pypi.org/pypi/flahax/{version}/json', timeout=30) as reply:
            return {f['filename']: f['digests']['sha256'] for f in json.load(reply)['urls']}
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        return {}


def prune(dist, remote):
    """Delete the files of ``dist`` PyPI already holds; return the names left to upload."""
    paths = sorted(Path(dist).iterdir())
    digests = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    for path, digest in digests.items():
        if remote.get(path.name, digest) != digest:
            sys.exit(f'::error::{path.name} on PyPI differs from the built file')
    for path in paths:
        if path.name in remote:
            path.unlink()
    return [p.name for p in paths if p.name not in remote]


def main(argv=None, opener=urllib.request.urlopen):
    """Write ``publish=`` (guard) or ``upload=`` (prune) to the step output file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('guard', 'prune'))
    parser.add_argument('--version', required=True)
    parser.add_argument('--output', required=True, help='the GITHUB_OUTPUT file')
    parser.add_argument('--dist', default='dist')
    args = parser.parse_args(argv)
    remote = published(args.version, opener)
    if args.command == 'guard':
        key = 'publish'
        needed = [name for name in expected(args.version) if name not in remote]
    else:
        key = 'upload'
        needed = prune(args.dist, remote)
    print(f'flahax {args.version}: {", ".join(needed) or "nothing"} to upload')
    with open(args.output, 'a', encoding='utf-8') as stream:
        stream.write(f'{key}={"true" if needed else "false"}\n')


if __name__ == '__main__':
    main()
