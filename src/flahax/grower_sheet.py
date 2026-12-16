# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The ``flahax mix`` batch sheet: one clean page for the grower, the
nutrient table and every note for the agronomist.

Depth 1 (grower) is the status and its reasons, what the solution will
contain (target against achieved), the tank cards, the acid container
and the checks; chemistry notes are only counted in one line. Depth 2
(agronomist) replaces the short table with the nutrient table (target,
water, required, achieved, final, diff) and adds the limits, the pH path
and every note. Depth 3 (developer, manager) writes the full report
beside it. Every number comes from ``summarize_batch``, i.e. from the
recipe that is weighed.
"""

import re

from .result_wording import (
    diagnostic_reason,
    difference_text,
    matrix_lines,
    missed_rows,
    missed_target,  # noqa: F401 (re-exported)
    ph_goal,
    STATUS_WORDS,
    limit_rows,
    miss_difference,
    review_reason,
    reagent_line,
    reagent_preparation_lines,
    reagent_preparation,
    nitrogen_paragraphs,
)
from .report_html import SHEET_STYLE, page
from .report_format import (
    ec_text,
    below_checklist_precision,
    checklist_grams,
    grams,  # noqa: F401
    litres,
    millilitres,
    number,
    text,
)

LABEL = {'N_NO3': 'NO3-N', 'N_NH4': 'NH4-N', 'N_UREA': 'Urea-N'}
REASON_WORDS = {
    '(no_source)': '(no product supplies it)',
    '(conflicting_targets)': '(conflicts with other targets)',
}


def readable(warning):
    """A warning in grower words: NO3-N for N_NO3, plain reasons, "pH
    adjustment:" for a stage.
    """
    stage = re.match(r'([a-z]+(?:_[a-z]+)*): ', warning)
    if stage:
        name = stage.group(1).replace('_', ' ')
        name = 'pH' + name[2:] if name.startswith('ph ') else name.capitalize()
        warning = f'{name}: {warning[stage.end() :]}'
    for code, words in REASON_WORDS.items():
        warning = warning.replace(code, words)
    return re.sub(r'\bN_(NO3|NH4|UREA)\b', lambda m: LABEL[m.group(0)], warning)


CARD_STYLE = (
    SHEET_STYLE
    + """
.cards{display:grid;grid-template-columns:1fr 1fr;gap:8px}.card{border:1.5px solid #103f49;border-radius:6px;padding:7px 10px}
.card h2{margin:0 0 4px}.ok{border-color:#116c73;background:#eef7f7}.hi{color:#b3261e;font-weight:600}
.muted{color:#6b7f88}.wide{grid-column:1/-1}
@media(max-width:640px){main{padding:12px}.cards{grid-template-columns:1fr}}
"""  # noqa: E501
)


def key_reasons(summary):
    """The warnings that change what the grower does: a blocked stage, a
    hard limit, a stock that won't dissolve. Every other note (ion
    balance, assay differences, saturation, model limits) is for the
    agronomist depth.
    """
    stopped = tuple(
        f'{name}:' for name, s in (summary.get('stages') or {}).items() if s['status'] == 'blocked'
    )
    return [
        w
        for w in summary['warnings']
        if w.startswith(stopped)
        or 'exceeds the declared' in w
        or ' does not dissolve in tank ' in w
    ]


def unlisted_reasons(summary):
    """The blocking reasons the matrix lines do not already say."""
    lines = ' '.join(matrix_lines(summary))
    return [w for w in key_reasons(summary) if w not in lines]


def notes_phrase(summary):
    """The one line that counts the notes left for the agronomist depth, or
    an empty string when there are none.
    """
    n = len(summary['warnings']) - len(key_reasons(summary))
    return f'{n} note{"s" if n != 1 else ""} for your agronomist' if n > 0 else ''


NUTRIENT_NAMES = {
    'N_NO3': 'Nitrate (NO3-N)',
    'N_NH4': 'Ammonium (NH4-N)',
    'N_UREA': 'Urea (urea-N)',
    'P': 'Phosphorus (P)',
    'K': 'Potassium (K)',
    'Ca': 'Calcium (Ca)',
    'Mg': 'Magnesium (Mg)',
    'S': 'Sulfur (S)',
    'Si': 'Silicon (Si)',
    'Fe': 'Iron (Fe)',
    'Mn': 'Manganese (Mn)',
    'Zn': 'Zinc (Zn)',
    'B': 'Boron (B)',
    'Cu': 'Copper (Cu)',
    'Mo': 'Molybdenum (Mo)',
}


def pair_text(target, achieved):
    """A target and what the recipe achieves, written alike so the column
    reads evenly: one decimal from 10 mg/L up, two below.
    """
    decimals = 1 if max(abs(target), abs(achieved)) >= 10 else 2
    return f'{target:,.{decimals}f}', f'{achieved:,.{decimals}f}'


def difference_cell(row):
    """A nutrient's difference as ``mg/L (percent)``; no sign on a rounded zero."""
    mg = round(row['diff_mg_l'], 2)
    amount = '0.00' if mg == 0 else f'{mg:+.2f}'
    return f'{amount} ({difference_text(row["diff_pct"])})'


def target_rows(summary):
    """Per nutrient with a target: name, target and achieved (the final
    concentration) written alike, and the difference in percent;
    ``outside`` marks a miss outside the declared range, or any miss when
    no range is declared.
    """
    missed = {r['symbol'] for r in missed_rows(summary)}
    rows = []
    for r in agronomist_rows(summary):
        if not r['target']:
            continue
        target, achieved = pair_text(r['target'], r['final'])
        rows.append(
            dict(
                name=NUTRIENT_NAMES.get(r['nutrient'], r['nutrient']),
                target=target,
                achieved=achieved,
                difference=difference_text(r['diff_pct']),
                outside=r['nutrient'] in missed,
            )
        )
    return rows


def agronomist_rows(summary):
    """Per nutrient: target, water, required (target - water), achieved
    (final - water), final, diff (final - target).
    """
    water = summary['water']['analysis_mg_per_litre']
    rows = []
    for r in summary['formulation']['rows']:
        target, final, w = r['target'], r['final'], water.get(r['symbol'], 0.0)
        if target is None and final < 1e-6:
            continue
        rows.append(
            dict(
                nutrient=r['symbol'],
                target=target,
                water=w,
                required=None if target is None else target - w,
                achieved=final - w,
                final=final,
                diff_mg_l=None if target is None else final - target,
                diff_pct=None if not target else 100.0 * (final - target) / target,
                source=r.get('source', []),
            )
        )
    return sorted(rows, key=lambda r: r['target'] is None)


def limited_by(volumes):
    """In fill mode, the container that sets the batch when another one
    could hold more.
    """
    if not volumes or volumes.get('mode') != 'fill':
        return ''
    capacity = {name: volumes['capacity_litres'][name] for name in ('A', 'B')}
    smallest = min(capacity, key=capacity.get)
    if all(c == capacity[smallest] for c in capacity.values()):
        return ''
    name = f'tank {smallest}'
    return f' (your {litres(capacity[smallest])} L {name} sets the batch)'


def _grams(product):
    return checklist_grams(product['gramsPerBatch'])


def _tank_card(tank, volumes, reason):
    name = tank['name']
    blocked = reason is not None
    head = (
        (
            f'prepare <b>{litres(volumes["prepared_litres"][name])} L</b> in your '
            f'{litres(volumes["capacity_litres"][name])} L tank{limited_by(volumes)}'
        )
        if volumes and not blocked
        else (f'not to be prepared ({reason})' if blocked else '')
    )
    box = '<span class="muted">-</span>' if blocked else '<span class="tick"></span>'
    rows = ''.join(
        f'<tr><td>{"" if below_checklist_precision(p["gramsPerBatch"]) else box}</td>'
        f'<td>{text(p["name"])}</td><td class="num">{_grams(p)}</td></tr>'
        for p in tank['products']
    )
    rule = (
        ''
        if tank['acid_allowed']
        else f'<p class="small"><b>Never add acid to tank {text(name)}.</b></p>'
    )
    return (
        f'<div class="card"><h2>Tank '
        f'{text(name)}</h2><p>{head}</p><table><tbody>{rows}</tbody></table>'
        f'{rule}</div>'
    )


def _reagent_card(summary, volumes):
    ph = summary['ph']
    chosen = ph and ph['selected']
    if not chosen or ph.get('direction') == 'none':
        return (
            f'<div class="card warn"><h2>pH reagent</h2><p>{text(reagent_line(summary))}</p></div>'
        )
    if chosen['volume_ml_per_batch'] is None:
        return f'<div class="card"><h2>pH reagent</h2><p>{text(reagent_line(summary))}</p></div>'
    preparation = reagent_preparation(summary)
    if preparation and preparation['status'] == 'blocked':
        return (
            f'<div class="card warn"><h2>pH reagent</h2>'
            f'<p>{text(preparation["message"])}</p></div>'
        )
    title = 'Acid' if chosen['direction'] == 'acid' else 'pH reagent'
    per_1000 = chosen['volume_ml_per_batch'] * 1000.0 / summary['batch_litres']
    container = ''.join(f'<p>{text(line)}</p>' for line in reagent_preparation_lines(summary))
    return (
        f'<div class="card"><h2>{title}</h2><p><b>{text(chosen["product"])}</b> '
        f'({text(chosen["formula"])}): '
        f'{millilitres(per_1000)} mL per 1,000 L of irrigation, on its own '
        f'injector.</p>{container}'
        + (
            '<p class="small"><b>Add acid to water, never water to acid.</b></p>'
            if chosen['direction'] == 'acid'
            else ''
        )
        + '</div>'
    )


def _contents_card(summary):
    """What the solution will contain: target against achieved, mg/L."""
    body = ''.join(
        f'<tr><td>{text(r["name"])}</td><td class="num">{r["target"]}</td>'
        f'<td class="num">{r["achieved"]}</td>'
        f'<td class="num{" hi" if r["outside"] else ""}">{r["difference"]}</td></tr>'
        for r in target_rows(summary)
    )
    return (
        '<div class="card wide"><h2>What the solution will contain, mg/L</h2><table><thead><tr>'
        '<th>Nutrient</th><th class="num">Target</th><th class="num">Achieved</th>'
        f'<th class="num">Difference</th></tr></thead><tbody>{body}</tbody></table></div>'
    )


def _check_card(summary):
    ec = summary['ec']
    expected = f'{ec_text(ec, about=True)} mS/cm' if ec_text(ec) else 'measure'
    return (
        '<div class="card"><h2>Check after mixing</h2><table><tbody>'
        f'<tr><td>pH</td><td>expect {ph_goal(summary)}</td><td><span '
        f'class="fill"></span></td></tr>'
        f'<tr><td>EC</td><td>{text(expected)}</td><td><span '
        f'class="fill"></span></td></tr></tbody></table></div>'
    )


def _agronomist_section(summary):
    missed = {r['symbol'] for r in missed_rows(summary)}

    def cell(v, digits=2):
        return '' if v is None else number(v, digits)

    body = ''
    for r in agronomist_rows(summary):
        name = LABEL.get(r['nutrient'], r['nutrient'])
        if r['target'] is None:
            source = ', '.join(r['source']) or 'water'
            body += (
                f'<tr class="muted"><td>{text(name)}<br><span class="small">from '
                f'{text(source)}, not in formula'
                f'</span></td><td></td><td class="num">{cell(r["water"])}</td><td></td>'
                f'<td class="num">{cell(r["achieved"])}</td><td '
                f'class="num">{cell(r["final"])}</td><td></td></tr>'
            )
            continue
        miss = r['nutrient'] in missed
        hi = ' class="num hi"' if miss else ' class="num"'
        difference = miss_difference(r['target'], r['final']) if miss else difference_cell(r)
        body += (
            f'<tr><td>{text(name)}</td><td class="num">{cell(r["target"])}</td><td '
            f'class="num">{cell(r["water"])}</td>'
            f'<td class="num">{cell(r["required"])}</td><td class="num">{cell(r["achieved"])}</td>'
            f'<td class="num">{cell(r["final"])}</td><td{hi}>{difference}</td></tr>'
        )
    table = (
        '<h2>Nutrients, mg/L in the irrigation solution</h2><div '
        'class="table-scroll"><table><thead><tr>'
        '<th>Nutrient</th><th class="num">Target</th><th class="num">From water</th><th '
        'class="num">Required</th>'
        '<th class="num">Achieved</th><th class="num">Final</th><th '
        'class="num">Diff</th></tr></thead>'
        f'<tbody>{body}</tbody></table></div><p class="small">Required = target - water; '
        f'achieved = fertilizers '
        '+ pH reagent; final = water + achieved; diff = final - target (in red when the target is '
        'missed outside the declared range, or not met within the numerical tolerance when no '
        'range applies).</p>' + nitrogen_paragraphs(summary)
    )
    limits = ''.join(
        f'<li>{text(r[0])}: {r[2]} of {r[1]} mg/L ({text(r[4])})</li>' for r in limit_rows(summary)
    )
    ph, chem = summary['ph'], summary.get('chemistry')
    path = []
    if chem:
        path.append(f'water {number(chem["water_ph"], 2)}')
    if ph and ph.get('mixed_ph') is not None:
        path.append(f'after fertilizers {number(ph["mixed_ph"], 2)}')
    if ph and ph.get('direction') != 'none' and ph['selected']:
        path.append(f'after {ph["selected"]["direction"]} {number(ph["target_ph"], 2)}')
        adds = ', '.join(
            f'{LABEL.get(k, k)} {number(v, 2)} mg/L'
            for k, v in (ph['selected'].get('nutrient_contribution') or {}).items()
        )
    else:
        adds = ''
    shown = key_reasons(summary)  # already in the status box
    reasons = ''.join(
        f'<li>{text(readable(w))}</li>' for w in summary['warnings'] if w not in shown
    )
    # The status box above lists each assumed amount with the status
    # matrix (#542).
    undeclared = (
        'only the assumed amounts listed above apply'
        if summary.get('assumed_limits') and summary.get('matrix')
        else 'none are assumed'
    )
    return (
        table
        + (
            f'<h2>Limits (laboratory basis)</h2><ul class="small">{limits}</ul>'
            if limits
            else f'<p class="small">No maximum concentrations declared; {undeclared}.</p>'
        )
        + (
            f'<h2>pH</h2><p>{" &rarr; ".join(path)}'
            + (f'. The reagent adds {text(adds)}.' if adds else '')
            + '</p>'
            if path
            else ''
        )
        + (f'<h2>Why review</h2><ul class="small">{reasons}</ul>' if reasons else '')
    )


def render_mix_sheet(summary, depth=1):
    """Printable sheet: depth 1 tank cards; depth 2 and 3 add the
    nutrient table, limits and pH path.
    """
    from .canonical_result import verify_summary

    verify_summary(summary)
    s, volumes = summary, summary.get('volumes')
    reason = diagnostic_reason(s)
    blocked = reason is not None
    css = {'ready': 'ok', 'requires_review': 'warn', 'blocked': 'stop'}[s['status']]
    supplied = volumes['irrigation_litres'] if volumes else s['batch_litres']
    notes = ''.join(f'<li>{text(readable(w))}</li>' for w in unlisted_reasons(s))
    matrix_items = ''.join(f'<li>{text(readable(line))}</li>' for line in matrix_lines(s))
    head = (
        f'<h1>{text(s["title"])}</h1><div class="meta">FlahaX {text(s["flahax_version"])} '
        f'&middot; '
        f'{number(supplied, 0)} L of irrigation at 1:{s["tanks"]["injection_ratio"]:g} &middot; '
        f'pH '
        f'{ph_goal(s)} &middot; {text(s["water_label"])}</div>'
        f'<div class="box {css}"><b>{text(STATUS_WORDS[s["status"]].capitalize())}.</b>'
        + (f' {text(review_reason(s))}' if s['status'] == 'requires_review' else '')
        + (f'<ul class="small">{matrix_items}</ul>' if matrix_items else '')
        + (f'<ul class="small">{notes}</ul>' if notes else '')
        + '</div>'
    )
    cards = ''.join(_tank_card(t, volumes, reason) for t in s['tanks']['tanks'])
    if not blocked:
        cards += _reagent_card(s, volumes) + _check_card(s)
    if depth < 2:
        cards = _contents_card(s) + cards
    body = (
        head + f'<div class="cards">{cards}</div>' + (_agronomist_section(s) if depth >= 2 else '')
    )
    if depth < 2 and notes_phrase(s):
        body += (
            f'<p class="small">{notes_phrase(s)}: chemistry notes and model limits are in the '
            f'agronomist report (<code>flahax mix</code>, output 2).</p>'
        )
    body += (
        '<p class="small">Planning calculation from FlahaX; not a dosing instruction. Confirm '
        'products and '
        'assays against your supplier certificates.</p>'
    )
    from .report_html import result_reference

    return page(s['title'] + ' - batch sheet', body + result_reference(s), CARD_STYLE)
