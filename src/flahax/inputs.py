# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The one place a caller-supplied number is checked, and a caller-supplied JSON
file is read.

A number is accepted when it is an ``int`` or ``float`` (never a ``bool``,
a string or ``None``) that is finite and inside the bounds the caller
declares. Nothing else blocks: a limit the model cannot guarantee is
reported with the result, never added here as a gate (ADR 0001).
"""

from __future__ import annotations

import json
import math
import sys
import unicodedata

from .composition import InputError


class DeliveryError(InputError):
    """A delivery-planning input failure with a stable machine-readable
    code.

    ``details`` holds optional machine-readable facts about the failure, for example the stage,
    iteration count and residual of a solver that did not converge (#348).
    """

    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code = code
        self.details = details


def finite(value) -> bool:
    """``math.isfinite``, answering False for an integer too large for a float (#422, #482)."""
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def number(
    value,
    name: str,
    *,
    minimum: float | None = 0.0,
    positive: bool = False,
    maximum: float | None = None,
    code: str | None = None,
    type_code: str = "invalid_value",
) -> float:
    """Return ``value`` as a float, or raise ``DeliveryError``.

    ``minimum`` is inclusive and ``None`` allows any finite value;
    ``positive`` additionally excludes zero; ``maximum`` is inclusive.
    ``code`` replaces every failure code (a domain's own code); without
    it a missing value is ``missing_field``, a wrong type is
    ``type_code``, a non-finite value is ``invalid_value`` and a value
    outside its bounds is ``out_of_range``.
    """
    if value is None:
        raise DeliveryError(code or "missing_field", f"{name} is required")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DeliveryError(code or type_code, f"{name} must be a number")
    if not finite(value):
        raise DeliveryError(code or "invalid_value", f"{name} must be finite")
    if (
        (minimum is not None and value < minimum)
        or (positive and value <= 0)
        or (maximum is not None and value > maximum)
    ):
        raise DeliveryError(code or "out_of_range", f"{name} is outside its permitted range")
    return float(value)


# The largest JSON file or stdin text read; the lab workbook reader uses the same bound (#434).
MAX_JSON_BYTES = 10 * 1024 * 1024


class _DuplicateKey(Exception):
    def __init__(self, key):
        super().__init__(key)
        self.key = key


def _reject_duplicates(pairs):
    """``json.loads`` keeps the last of a repeated key; a merged or hand-edited file would then
    lose the first one without a word (#413).
    """
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKey(key)
        result[key] = value
    return result


def loads(text, where):
    """Parse JSON text, or raise a ``DeliveryError`` that names ``where`` it came from.

    Syntax errors stay ``json.JSONDecodeError`` so each caller keeps its own wording. A key
    repeated in one object, nesting too deep for the parser and a number with too many digits
    are refused by name instead of being resolved silently or ending in a traceback.
    """
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicates)
    except _DuplicateKey as exc:
        raise DeliveryError(
            'duplicate_key',
            f'{where} has a duplicate key {exc.key!r} in one object; keep only one of them',
        ) from None
    except RecursionError:
        raise DeliveryError('invalid_json', f'{where} is nested too deeply to read') from None
    except json.JSONDecodeError:
        raise
    except ValueError:  # an integer literal past Python's digit limit
        raise DeliveryError(
            'invalid_value', f'{where} has a number with too many digits to be a measurement'
        ) from None


def read_stdin_json():
    """The JSON object on standard input, ignoring a UTF-8 byte-order mark (#423) and refusing
    text over ``MAX_JSON_BYTES`` characters (#434).
    """
    text = sys.stdin.read(MAX_JSON_BYTES + 1)
    if len(text) > MAX_JSON_BYTES:
        raise DeliveryError('file_too_large', 'stdin is larger than 10 MB')
    return loads(text.removeprefix('﻿'), 'stdin')


def text_without_controls(value, label):
    """``value`` when it carries no control, invisible-format or unpaired surrogate character,
    else a ``DeliveryError`` that does not repeat it. A name is printed on the terminal and
    sheets, and an escape sequence in it could rewrite what the grower reads (#430); a surrogate
    cannot be written to them at all (#478).
    """
    if any(unicodedata.category(char) in ('Cc', 'Cf', 'Cs') for char in value):
        raise DeliveryError('invalid_value', f'{label} has a control character')
    return value


def read_json(path, what):
    """A JSON file's content, or a DeliveryError that names the file and
    the line (#117).
    """
    # Imported here: only commands that read a file need pathlib (#342).
    from pathlib import Path

    try:
        with open(Path(path), 'rb') as stream:
            raw = stream.read(MAX_JSON_BYTES + 1)
    except FileNotFoundError:
        raise DeliveryError('missing_file', f'{what} file {path} was not found') from None
    except OSError as exc:
        raise DeliveryError(
            'missing_file', f'{what} file {path} cannot be read: {exc.strerror}'
        ) from None
    if len(raw) > MAX_JSON_BYTES:
        raise DeliveryError('file_too_large', f'{what} file {path} is larger than 10 MB')
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise DeliveryError(
            'invalid_encoding', f'{what} file {path} is not UTF-8 text; save it as UTF-8'
        ) from None
    try:
        return loads(text, f'{what} file {path}')
    except json.JSONDecodeError as exc:
        raise DeliveryError(
            'invalid_json',
            f'{what} file {path} is not valid JSON: {exc.msg.removesuffix(" at")} at line '
            f'{exc.lineno}, '
            f'column {exc.colno}',
        ) from None
