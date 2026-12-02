# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Write an output folder whole or not at all, and find out before a long calculation
whether it can be written (#419, #426).
"""

import os
from pathlib import Path
import shutil
import tempfile

from .delivery_contracts import DeliveryError


def _staging(folder):
    """A new empty folder next to ``folder``; raises a named error if that is impossible."""
    try:
        folder.parent.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=f'.{folder.name}-', suffix='.tmp', dir=folder.parent))
    except OSError as exc:
        raise DeliveryError(
            'output_unwritable', f'cannot write to {folder.parent}: {exc.strerror or exc}'
        ) from exc


def check_writable(folder):
    """Raise a named error now if the sheets could not be written to ``folder`` later."""
    os.rmdir(_staging(Path(folder)))


def _keep_summary(files):
    """Save the summary JSON in the temporary folder so a finished calculation is not lost;
    returns a sentence that says where, or nothing.
    """
    text = files.get('summary.json')
    if text is None:
        return ''
    handle, name = tempfile.mkstemp(prefix='flahax-summary-', suffix='.json')
    with os.fdopen(handle, 'wb') as stream:
        stream.write(text.encode('utf-8'))
    return f' The calculation finished; saved the summary to {name}.'


def write_folder(folder, files):
    """Write ``files`` (name -> text) into a new ``folder`` in one step: they go to a
    temporary sibling folder that is renamed into place, and nothing is left behind on a
    failure.
    """
    folder = Path(folder)
    staging = _staging(folder)
    try:
        for name, content in files.items():
            (staging / name).write_bytes(content.encode('utf-8'))
        if folder.exists():
            raise DeliveryError(
                'output_exists', f'{folder} already exists; choose a new directory'
            )
        os.rename(staging, folder)
    except OSError as exc:
        shutil.rmtree(staging, ignore_errors=True)
        raise DeliveryError(
            'output_unwritable',
            f'cannot write {folder}: {exc.strerror or exc}.' + _keep_summary(files),
        ) from exc
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
