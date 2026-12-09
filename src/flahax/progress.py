# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Progress of long calculations, for the command line and the mix screen (#525).

The calculations call ``report``; it does nothing unless a caller listens with
``reporting``, so library results and the API stay silent and unchanged. There is
no time limit: the searches keep their count limits, and a progress line shows that
a slow run is still working.
"""

from contextlib import contextmanager
from contextvars import ContextVar
import sys
import time

_listener: ContextVar = ContextVar('progress_listener', default=None)


def report(stage, done=None, total=None):
    """Tell the current listener, if any, that ``stage`` is running (``done`` of
    ``total`` when counted).
    """
    listener = _listener.get()
    if listener is not None:
        listener(stage, done, total)


@contextmanager
def reporting(listener):
    """Send every ``report`` made inside the block to ``listener(stage, done, total)``."""
    token = _listener.set(listener)
    try:
        yield
    finally:
        _listener.reset(token)


def describe(stage, done=None, total=None):
    """One progress line: ``stage``, ``stage 12`` or ``stage 12/33``."""
    if done is None:
        return stage
    return f'{stage} {done}/{total}' if total else f'{stage} {done}'


def line_writer(command, stream=None, interval=1.0, clock=time.monotonic):
    """A listener printing ``flahax COMMAND: stage 12/33`` lines to ``stream``
    (standard error by default): each new stage at once, then at most one line
    per ``interval`` seconds.
    """
    last = {'stage': None, 'at': None}

    def listener(stage, done, total):
        now = clock()
        if stage == last['stage'] and now - last['at'] < interval:
            return
        last.update(stage=stage, at=now)
        print(
            f'flahax {command}: {describe(stage, done, total)}',
            file=sys.stderr if stream is None else stream,
            flush=True,
        )

    return listener
