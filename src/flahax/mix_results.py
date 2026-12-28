# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The ``flahax mix`` results screen: the Tanks, Nutrients and Notes
views of one batch.

Every value comes from the batch ``summary`` through the helpers the
batch sheet uses, with the sheet's rounding, so the screen and the sheet
always agree.
"""

from .float_sum import float_sum
from .result_wording import (
    decision_line,
    decision_style,
    diagnostic_reason,
    matrix_summary,
    matrix_tone,
    miss_difference,
    missed_rows,
    review_reason,
    qualification_lines,
)
from . import __version__
from .result_wording import reagent_line, reagent_preparation_lines, rounded_dose_rows
from .report_format import below_checklist_precision, checklist_grams, litres, number
from .grower_sheet import (
    LABEL,
    STATUS_WORDS,
    agronomist_rows,
    difference_cell,
    key_reasons,
    limited_by,
    readable,
)
from .mix_tui import MIN_HEIGHT, MIN_WIDTH, SMALL, cut, paint, wrap

VIEWS = ('Tanks', 'Nutrients', 'Notes')
KEYS = 'Tab Next view   {up}{down} Scroll   Q Quit'
COLUMNS = (('Nutrient', 7), ('Target', 8), ('From water', 10), ('Required', 8))
COLUMNS += (('Achieved', 8), ('Final', 8), ('Diff', 18))


def first_view(summary):
    """The view the results open on: Notes for a blocked plan, else
    Tanks.
    """
    return 2 if summary['status'] == 'blocked' else 0


def handle_results(view, scroll, key):
    """(view, scroll, quit) after one key on the results screen."""
    if key in ('q', 'Q', 'ESC'):
        return view, scroll, True
    if key in ('TAB', 'RIGHT'):
        return (view + 1) % len(VIEWS), 0, False
    if key in ('SHIFT_TAB', 'LEFT'):
        return (view - 1) % len(VIEWS), 0, False
    if key == 'UP':
        return view, max(0, scroll - 1), False
    if key == 'DOWN':
        return view, scroll + 1, False
    return view, scroll, False


def _card(title, rows, width, g):
    inner = width - 4
    top = f'{g["tl"]}{g["h"]} {title} '
    out = [[(top + g['h'] * max(0, width - len(top) - 1) + g['tr'], 'accent')]]
    for row in rows:
        text = ''.join(t for t, _ in row)
        pad = ' ' * max(0, inner - len(text))
        out.append([(f'{g["v"]} ', 'accent')] + row + [(pad + f' {g["v"]}', 'accent')])
    out.append([(g['bl'] + g['h'] * (width - 2) + g['br'], 'accent')])
    return out


def _tank_rows(summary, width, g):
    if 'volumetric_stocks' in summary:
        blocked = diagnostic_reason(summary) is not None
        rows = [[('Diagnostic quantities only', 'error')]] if blocked else []
        delivered = summary['volumetric_stocks']
        if delivered is not None:
            for name, dose, units in rounded_dose_rows(delivered):
                rows += [[(line, None)] for line in wrap(f'{name}: {dose} {units}', width - 4)]
        return _card('Rounded batch doses', rows, width, g)
    volumes, reason = summary['volumes'], diagnostic_reason(summary)
    blocked = reason is not None
    inner, rows = width - 4, []
    for tank in summary['tanks']['tanks']:
        name = tank['name']
        head = (
            f'not to be prepared ({reason})'
            if blocked
            else f'prepare {litres(volumes["prepared_litres"][name])} L in your '
            f'{litres(volumes["capacity_litres"][name])} L tank{limited_by(volumes)}'
        )
        body = [[(line, 'error' if blocked else None)] for line in wrap(head, inner, lines=4)]
        for product in tank['products']:
            mass = product['gramsPerBatch']
            weight = checklist_grams(mass)
            marker = '-' if blocked or below_checklist_precision(mass) else '[ ]'
            label = cut(f'{marker} {product["name"]}', inner - len(weight) - 1, g)
            gap = max(1, inner - len(label) - len(weight))
            body.append([(label + ' ' * gap, None), (weight, 'accent')])
        if not tank['acid_allowed']:
            body.append([('no acid in this tank', 'dim')])
        rows += _card(f'Tank {name}', body, width, g)
    selected = summary['ph'] and summary['ph']['selected']
    if (
        selected
        and not blocked
        and summary['ph'].get('direction') != 'none'
        and selected['volume_ml_per_batch'] is not None
    ):
        ph = summary['ph']
        body = [
            *[[(line, None)] for line in wrap(selected['product'], inner)],
            *[
                [(line, None)]
                for instruction in reagent_preparation_lines(summary)
                for line in wrap(instruction, inner)
            ],
            *(
                [[('Add acid to water, never water to acid.', 'warn')]]
                if selected.get('direction') == 'acid'
                else []
            ),
            [
                (
                    f'pH after fertilizers {number(ph["mixed_ph"], 2)}, after '
                    f'{selected["direction"]} {number(ph["target_ph"], 2)} (measure it)',
                    None,
                )
            ],
        ]
        rows += _card('Acid' if selected['direction'] == 'acid' else 'pH reagent', body, width, g)
    elif not blocked:
        rows += _card('pH reagent', [[(reagent_line(summary), 'warn')]], width, g)
    checks = summary['solubility'] or []
    if any(c['status'] == 'exceeds' for c in checks):
        dissolves = 'a product exceeds its single-product limit (see Notes)'
    elif not checks or any(c['status'] != 'ok' for c in checks):
        dissolves = 'solubility not checked for every product'
    else:
        dissolves = f'single-product limits checked; mixture unqualified {g["tick"]}'
    ratio = summary['tanks']['injection_ratio']
    mode = 'prepared full' if volumes.get('mode') == 'fill' else 'one irrigation'
    temperature = summary['tanks'].get('temperature_c')
    footer = (
        f'1:{ratio:g} injection {g["dot"]} {mode}'
        + (f' {g["dot"]} {temperature:g} {g["deg"]}C' if temperature is not None else '')
        + f' {g["dot"]} {dissolves}'
    )
    rows.extend([[(line, 'dim')] for line in wrap(footer, width, lines=3)])
    return rows


def _nutrient_rows(summary):
    delivered = summary.get('volumetric_stocks')
    if delivered is not None:
        rows = [[('Rounded finished nutrients (elemental mg/L)', 'accent')]]
        rows.append([('Nutrient     Target       Nominal      Low          High', None)])
        targets = summary['sonneveld_target_design']['targets_mg_l']
        for key, target in targets.items():
            nominal = delivered['nutrient_mg_l'].get(key, 0)
            low, high = delivered['nutrient_bounds_mg_l'][key]
            values = ' '.join(f'{value:12.6g}' for value in (target, nominal, low, high))
            style = 'warn' if key in delivered['missed_targets'] else None
            rows.append([(f'{key:<8}{values}', style)])
        return rows

    def cell(value):
        return '' if value is None else number(value, 2)

    rows = [
        [
            (
                ' '.join(
                    name.rjust(w) if i else name.ljust(w) for i, (name, w) in enumerate(COLUMNS)
                ),
                'accent',
            )
        ]
    ]
    missed = {m['symbol'] for m in missed_rows(summary)}
    for r in agronomist_rows(summary):
        diff = (
            ''
            if r['target'] is None
            else miss_difference(r['target'], r['final'])
            if r['nutrient'] in missed
            else difference_cell(r)
        )
        cells = (
            LABEL.get(r['nutrient'], r['nutrient']),
            cell(r['target']),
            cell(r['water']),
            cell(r['required']),
            cell(r['achieved']),
            cell(r['final']),
            diff,
        )
        line = ' '.join(
            c.rjust(w) if i else c.ljust(w) for i, (c, (_, w)) in enumerate(zip(cells, COLUMNS))
        )
        style = 'dim' if r['target'] is None else 'warn' if r['nutrient'] in missed else None
        rows.append([(line, style)])
    ph, chemistry = summary['ph'], summary.get('chemistry')
    path = [f'water {number(chemistry["water_ph"], 2)}'] if chemistry else []
    if ph and ph.get('mixed_ph') is not None:
        path.append(f'after fertilizers {number(ph["mixed_ph"], 2)}')
    if ph and ph.get('direction') != 'none' and ph['selected']:
        path.append(f'after {ph["selected"]["direction"]} {number(ph["target_ph"], 2)}')
    if path:
        rows += [[]] + [[('pH: ' + ', '.join(path) + ' (measure it)', None)]]
    return rows


def _note_rows(summary, width):
    blocking = key_reasons(summary) if summary['status'] == 'blocked' else []
    ordered = blocking + [w for w in summary['warnings'] if w not in blocking]
    ordered += qualification_lines(summary)
    delivered = summary.get('volumetric_stocks')
    if delivered is not None:
        lower, upper = delivered['sampled_ph_range']
        preparation = [
            f'Rounded preparation sampled pH {lower:.6f} to {upper:.6f}.',
        ]
        ec_range = delivered['ec25_range_ms_cm']
        if ec_range is not None:
            ec_low, ec_high = ec_range
            preparation.append(f'Modeled EC at 25 °C {ec_low:.5f} to {ec_high:.5f} mS/cm.')
        elif delivered['ec25_ms_cm'] is not None:
            preparation.append(f'Modeled EC at 25 °C {delivered["ec25_ms_cm"]:.5f} mS/cm.')
        reserve = 100 * delivered['nutrient_ceiling_reserve']
        for key, cap in delivered['effective_maximum_concentrations'].items():
            upper = delivered['nutrient_bounds_mg_l'][key][1]
            preparation.append(
                f'{key} upper bound {upper:.5f} mg/L against a {cap:g} mg/L ceiling '
                f'after {reserve:g}% reserve.'
            )
        ordered = preparation + ordered
    rows = []
    for warning in ordered:
        style = 'error' if warning in blocking else None
        for i, line in enumerate(wrap(readable(warning), width - 4, lines=10**6)):
            rows.append([(('- ' if i == 0 else '  ') + line, style)])
    return rows or [[('No notes.', 'dim')]]


def results_lines(summary, view, width, height, scroll, g, output, message=None):
    """The lines to draw for one results view, scrolled by ``scroll``
    rows.

    ``message`` (a question such as the leave confirmation) replaces the
    "Sheets:" line.
    """
    from .canonical_result import verify_summary

    verify_summary(summary)
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        return [SMALL]
    usable = width - 1
    title = f'  F L A H A X   /   MIX   {summary["title"]}'
    tabs = [('  ', None)]
    for i, name in enumerate(VIEWS):
        tabs.append((f' {name} ', 'selected' if i == view else 'dim'))
        tabs.append(('  ', None))
    status = STATUS_WORDS[summary['status']]
    used = float_sum(len(t) for t, _ in tabs)
    tabs.append((' ' * max(1, usable - used - len(status) - 2), None))
    style = decision_style(summary)
    tone = 'error' if style == 'stop' else style
    tabs.append((status, tone))
    lines = [
        paint([(title + __version__.rjust(max(1, usable - len(title))), 'accent')], usable, g),
        paint([('  ' + g['h'] * (usable - 4), 'accent')], usable, g),
        paint(tabs, usable, g),
        paint([('  ' + decision_line(summary), tone)], usable, g),
    ]
    card_width = min(usable - 2, 76)
    if view == 0:
        body = _tank_rows(summary, card_width, g)
    elif view == 1:
        body = _nutrient_rows(summary)
    else:
        body = _note_rows(summary, usable - 2)
    if summary['status'] == 'requires_review':
        body = [
            [(line, 'warn')] for line in wrap(review_reason(summary), usable - 2, lines=20)
        ] + body
    if view == 0 and matrix_summary(summary):
        body = [
            [(part, matrix_tone(summary))]
            for part in wrap(matrix_summary(summary), usable - 2, lines=2)
        ] + body
    room = height - 1 - len(lines) - 2
    scroll = max(0, min(scroll, len(body) - room))
    shown = body[scroll : scroll + room]
    if scroll > 0:
        shown[0] = [(f'{g["up"]} more above', 'warn')]
    if scroll + room < len(body):
        shown[-1] = [(f'{g["down"]} more below ({g["up"]}{g["down"]} to scroll)', 'warn')]
    for row in shown:
        lines.append(paint([('  ', None)] + row, usable, g))
    lines += [''] * (height - 3 - len(lines))
    footer = [(f'  {message}', 'warn')] if message else [(f'  Sheets: {output}', 'dim')]
    lines.append(paint(footer, usable, g))
    lines.append(paint([('  ' + KEYS.format(**g), 'dim')], usable, g))
    return lines
