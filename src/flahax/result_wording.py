# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""What a batch summary says, in words and display rows: reasons, qualifications,
reagent lines and the limit, solubility and dose rows the reports show."""

from decimal import Decimal
from fractions import Fraction

from .report_format import grams, litres, millilitres, number, text
from .requirement_fit import RELATIVE_TOLERANCE, ZERO_TARGET_TOLERANCE_MG_PER_L, met


def ph_goal(summary, digits=2):
    """The pH the batch is planned to: a point, or "low to high" for an acceptable interval."""
    interval = summary.get('target_ph_interval')
    if interval:
        return f'{number(interval[0], digits)} to {number(interval[1], digits)}'
    return number(summary['target_ph'], digits)


def nitrogen_notes(summary):
    """Plain lines for the nutrient table: the ammonium allowance when
    it applies (G23) and total N when the formula declares nitrogen
    (D1).
    """
    formulation = summary['formulation']
    notes = []
    allowance = formulation.get('ammonium_allowance')
    if allowance:
        notes.append(
            f'Incidental NH4-N allowed up to {number(allowance["mgPerL"], 2)} mg/L '
            f'({number(allowance["fractionOfTotalN"] * 100, 2)} % of total N, cap '
            f'{number(allowance["absoluteCapMgPerL"], 2)} mg/L): {allowance["basis"]}'
        )
    total = formulation.get('total_n')
    if total and total['target'] is not None:
        status = 'a declared target' if total.get('fitted') else 'reported, not a target'
        notes.append(
            f'Total N: {number(total["final"], 2)} mg/L (sum of NO3-N, NH4-N and urea-N; {status})'
        )
    return notes


def nitrogen_paragraphs(summary):
    """``nitrogen_notes`` as small HTML paragraphs."""
    return ''.join(f'<p class="small">{text(note)}</p>' for note in nitrogen_notes(summary))


def extra_tank_note(grouping, available):
    """Say which pair, and which rule, needs a tank beyond the
    ``available`` ones.
    """
    names = [[p.name for p in t.products] for t in grouping.tanks]
    why = {frozenset((a, b)): reason for a, b, reason in grouping.separations}
    extra = names[available][0]
    ordinal = {1: 'second', 2: 'third', 3: 'fourth'}.get(available, f'{available + 1}th')
    for earlier in names[:available]:
        for name in earlier:
            if frozenset((extra, name)) in why:
                return (
                    f'Stock assignment needs a {ordinal} tank: {extra} cannot share with '
                    f'{name} ({why[frozenset((extra, name))]}). No separation is waived.'
                )
    return (
        f'Stock assignment needs {len(names)} tanks; only {available} supplied. '
        'No separation is waived.'
    )


STATUS_WORDS = {
    'ready': 'calculation complete, not physically validated',
    'requires_review': 'review required',
    'blocked': 'not usable as planned',
}

PREPARATION_WORDS = {
    'fits': 'fits your equipment',
    'not_verified': 'not verified',
    'does_not_fit': 'does not fit',
}

_CELL_WORDS = {'ready': 'ready', 'requires_review': 'review required', 'blocked': 'blocked'}
_CELL_LABELS = {
    'target_fit': 'Target fit',
    'chemical_stability': 'Chemical stability',
    'model_basis': 'Model basis',
}
_TONES = {
    'ready': 'ok',
    'fits': 'ok',
    'requires_review': 'warn',
    'not_verified': 'warn',
    'blocked': 'error',
    'does_not_fit': 'error',
}


STATUS_TEXT = {
    'ready': ('ok', 'Calculation checks passed; not physically validated.'),
    'requires_review': ('warn', 'Review required: unresolved qualifications remain.'),
    'blocked': ('stop', 'Not usable as planned: see the blocked stages and warnings.'),
}


_NUTRIENT_NAMES = {
    'N_NO3': 'nitrate nitrogen',
    'N_NH4': 'ammonium nitrogen',
    'N_UREA': 'urea nitrogen',
    'P': 'phosphorus',
    'K': 'potassium',
    'Ca': 'calcium',
    'Mg': 'magnesium',
    'S': 'sulfur',
    'Fe': 'iron',
    'Zn': 'zinc',
    'Mn': 'manganese',
    'B': 'boron',
    'Cu': 'copper',
    'Mo': 'molybdenum',
    'Si': 'silicon',
    'Na': 'sodium',
    'Cl': 'chloride',
}


def _magnitude(value):
    """Four significant digits, in decimal notation even for a small
    nonzero miss.
    """
    return format(Decimal(format(abs(value), '.4g')), 'f')


def miss_difference(target, final):
    """The signed gap between a final and a target concentration, in words."""
    delta = final - target
    sign = '+' if delta > 0 else '-'
    absolute = f'{sign}{_magnitude(delta)} mg/L'
    if target == 0:
        return absolute + '; relative difference undefined (zero target)'
    return f'{absolute} ({sign}{_magnitude(100 * delta / target)}%)'


def difference_text(diff_pct):
    """The difference in percent with one decimal; no sign on zero, and no
    percentage for a zero target.
    """
    if diff_pct is None:
        return 'undefined (zero target)'
    rounded = round(diff_pct, 1)
    return '0.0 %' if rounded == 0 else f'{rounded:+.1f} %'


def missed_target(row):
    """True when a row has a declared target (zero included) that its
    final value does not meet within the numerical tolerance (G25).
    """
    return row['target'] is not None and not met(row['target'], row['final'])


def range_applies(summary):
    """True when an acceptable range (declared or the default) covers at
    least one target; ``--range-percent 0`` and a Sonneveld batch in
    ``flahax mix`` have none.
    """
    return bool((summary.get('deviation_ranges') or {}).get('assessment'))


def inside_range(summary):
    """The nutrients whose final concentration is inside their acceptable range."""
    assessment = (summary.get('deviation_ranges') or {}).get('assessment') or []
    return {r['symbol'] for r in assessment if r['position'] == 'inside'}


def missed_rows(summary):
    """The formulation rows whose final concentration misses the target
    outside the acceptable range (every miss when no range applies). The
    status matrix, the sheets and the reports all name the same misses.
    """
    inside = inside_range(summary)
    return [
        r for r in summary['formulation']['rows'] if r['symbol'] not in inside and missed_target(r)
    ]


def target_attainment(summary):
    """(missed, inside): how many targets miss outside the acceptable range,
    and how many miss the exact target but lie inside it (#519). The card,
    the status paragraph and the formulation explanation all use these.
    """
    missed = len(missed_rows(summary))
    strict = len([r for r in summary['formulation']['rows'] if missed_target(r)])
    return missed, strict - missed


def _outside(summary):
    """How a count of misses is described: outside the acceptable range
    when one applies, otherwise simply missed (#540).
    """
    return 'outside the acceptable range' if range_applies(summary) else 'missed'


def _joined(findings):
    """The findings' distinct messages as one line: a sentence's full stop
    is dropped where another message follows.
    """
    messages = list(dict.fromkeys(f['message'] for f in findings))
    return '; '.join([*(m.removesuffix('.') for m in messages[:-1]), messages[-1]])


def matrix_rows(summary, *, paired=False):
    """The status matrix as (line, tone) pairs: one per recipe cell that has
    findings and always the preparation verdict; empty without a matrix.
    """
    matrix = summary.get('matrix')
    if not matrix:
        return []
    rows = []
    for cell, label in _CELL_LABELS.items():
        entry = matrix['cells'][cell]
        if entry['findings']:
            word = _CELL_WORDS[entry['state']]
            messages = _joined(entry['findings'])
            rows.append((f'{label}: {word} - {messages}', _TONES[entry['state']]))
    prep = matrix['preparation']
    line = decision_line(summary) if paired else f'Preparation: {PREPARATION_WORDS[prep["state"]]}'
    if prep['findings']:
        line += ' - ' + _joined(prep['findings'])
    if (summary.get('tanks') or {}).get('available_tanks_declared') is False and (
        'assumed' not in line
    ):
        line += ' (two tanks assumed; none declared)'
    rows.append((line, _TONES[prep['state']]))
    for item in summary.get('assumed_limits') or ():
        name = _NUTRIENT_NAMES.get(item['symbol'], item['symbol'])
        rows.append(
            (
                f'Assumed: {name} the products add ({item["product_mg_per_l"]:.3g} mg/L) needs '
                f'no declared maximum up to {item["amount_mg_per_l"]:.3g} mg/L, {item["basis"]}',
                None,
            )
        )
    return rows


def diagnostic_reason(summary):
    """Why the quantities are diagnostic only, or None: a blocked recipe, or a
    preparation that does not fit the declared equipment (the recipe status
    itself is unchanged by it).
    """
    if summary.get('status') == 'blocked':
        return 'not usable as planned'
    preparation = (summary.get('matrix') or {}).get('preparation') or {}
    if preparation.get('state') == 'does_not_fit':
        return 'preparation does not fit your equipment'
    return None


def decision_line(summary):
    """Keep the recipe and equipment verdicts together, even in short views."""
    matrix = summary.get('matrix') or {}
    if not matrix:
        return ''
    recipe = _CELL_WORDS[matrix['recipe']]
    if matrix['recipe'] == 'ready' and matrix.get('basis', {}).get('accepted_by_range'):
        recipe = 'within accepted ranges'
    prep = PREPARATION_WORDS[matrix['preparation']['state']]
    return f'Recipe: {recipe} | Preparation: {prep}'


def decision_style(summary):
    """A complete calculation alone cannot make the preparation green."""
    if diagnostic_reason(summary):
        return 'stop'
    if (summary.get('matrix') or {}).get('preparation', {}).get('state') == 'not_verified':
        return 'warn'
    return STATUS_TEXT[summary['status']][0]


def matrix_summary(summary):
    """One line with the state of every cell and the preparation verdict;
    empty without a matrix.
    """
    matrix = summary.get('matrix')
    if not matrix:
        return ''
    parts = [
        f'{label} {_CELL_WORDS[matrix["cells"][cell]["state"]]}'
        for cell, label in _CELL_LABELS.items()
    ]
    parts.append(f'Preparation {PREPARATION_WORDS[matrix["preparation"]["state"]]}')
    return ' | '.join(parts)


def matrix_tone(summary):
    """The tone for the one-line matrix summary: error when the recipe is blocked
    or the preparation does not fit, warn when a cell needs review, else None
    (a preparation that is only not verified is the usual case and stays plain).
    """
    matrix = summary.get('matrix')
    if not matrix:
        return None
    tones = [_TONES[matrix['recipe']], _TONES[matrix['preparation']['state']]]
    if 'error' in tones:
        return 'error'
    return 'warn' if _TONES[matrix['recipe']] == 'warn' else None


def matrix_lines(summary, *, paired=False):
    """The lines of ``matrix_rows`` without their tone."""
    return [line for line, _ in matrix_rows(summary, paired=paired)]


def review_reason(summary):
    """Why a batch needs review, quoting the weighed recipe."""
    formulation = summary['formulation']
    misses = missed_rows(summary)
    if misses:
        row = max(misses, key=lambda r: abs(r['final'] - r['target']))
        delta = row['final'] - row['target']
        name = _NUTRIENT_NAMES.get(row['symbol'], row['symbol'])
        reasons = [
            f'{name[:1].upper() + name[1:]} is {_magnitude(delta)} mg/L '
            f'{"above" if delta > 0 else "below"} target.'
        ]
        if len(misses) > 1:
            reasons.append(f'{len(misses)} nutrient targets missed in total.')
    else:
        reasons = ['All nutrient targets met.']
    incidental = formulation.get('incidental_review')
    if incidental is None:  # Previously saved reports lack the itemized assessment.
        limited = {r['symbol'] for r in summary['limits']}
        if formulation.get('ammonium_allowance'):
            limited.add('N_NH4')
        incidental = [
            r['symbol']
            for r in formulation['rows']
            if r['target'] is None and r['final'] > 0 and r['symbol'] not in limited
        ]
    for symbol in incidental:
        name = _NUTRIENT_NAMES.get(symbol, symbol)
        reasons.append(f'{name[:1].upper() + name[1:]} has no declared maximum.')
    ph = summary.get('ph') or {}
    if ph.get('unadjusted_ph') is None:
        reasons.append('pH adjustment could not be verified.')
    chemistry = summary['stages'].get('chemistry', {})
    if chemistry.get('status') == 'requires_review' and chemistry.get('message'):
        reasons.append(chemistry['message'])
    for limit in summary['limits']:
        if limit['balancingChangesDecision']:
            reasons.append(limit['note'])
    if summary.get('matrix') is None:  # Saved before the matrix: preparation stays in the reason.
        unchecked = [
            r.get('product') or 'an unidentified product'
            for r in summary['solubility']
            if r['status'] == 'not_checked'
        ]
        if unchecked:
            reasons.append('Stock solubility was not checked for ' + ', '.join(unchecked) + '.')
        if summary['tanks'].get('mixture_approved') is False:
            reasons.append('Mixed-stock solubility is unverified.')
    else:
        cells = summary['matrix']['cells']
        for item in cells['chemical_stability']['findings'] + cells['model_basis']['findings']:
            sentence = item['message'][:1].upper() + item['message'][1:] + '.'
            if sentence not in reasons and item['message'] not in ' '.join(reasons):
                reasons.append(sentence)
    return ' '.join(reasons)


def requested_ec_note(requested, ec):
    """How a requested EC (mS/cm) sits against the estimated range, or
    None without a request.
    """
    if requested is None or not ec or not ec.get('ec25_range_ms_cm'):
        return None
    low, high = ec['ec25_range_ms_cm']
    if low <= requested <= high:
        return 'compatible with the estimated range; target attainment unverified'
    distance = low - requested if requested < low else requested - high
    return f'requested {requested:.2f} mS/cm is {distance:.2f} mS/cm from the estimated range'


def status_explanations(summary):
    """Explain independent status scopes without changing calculation or
    acceptance flags.
    """
    explanations = {}
    matrix = summary.get('matrix') or {}
    basis = matrix.get('basis') or {}
    if basis.get('candidate_status') == 'requires_review' and matrix['recipe'] == 'ready':
        explanations['candidate'] = (
            'The candidate review used strict criteria. The final recipe passed the '
            'selected nutrient ranges and incidental limits. Equipment fit and physical '
            'validation are assessed separately.'
        )
    numerical = (summary.get('statuses') or {}).get('numerical')
    if numerical == 'stationary_point':
        explanations['numerical'] = (
            'Search reached local stationarity; this is not proof of a global optimum.'
        )
    formulation = summary.get('formulation') or {}
    if 'targets_met' in formulation:
        missed, inside = (
            target_attainment(summary)
            if 'rows' in formulation
            else (0 if formulation['targets_met'] else None, 0)
        )
        criterion = formulation.get('match_criterion') or dict(
            relative=RELATIVE_TOLERANCE, zero_target_mg_per_l=ZERO_TARGET_TOLERANCE_MG_PER_L
        )
        rule = (
            f'A target is met within {criterion["relative"]:g} of the target '
            f'(relative), or {criterion["zero_target_mg_per_l"]:g} mg/L for a declared zero.'
        )
        if formulation['targets_met']:
            explanations['formulation'] = (
                f'All nutrient targets are met. {rule} Other review reasons remain separate.'
            )
        elif missed == 0 and inside:
            explanations['formulation'] = (
                f'Nutrient targets are met within the acceptable range: {inside} '
                f'inside the range, none outside. {rule} Other review reasons remain separate.'
            )
        else:
            outside = f' {missed} {_outside(summary)}' if missed else ''
            extra = f', {inside} inside it' if inside and missed else ''
            explanations['formulation'] = (
                f'Nutrient targets are not all met{":" if outside else "."}{outside}'
                f'{extra}{"." if outside else ""} {rule} '
                'This does not prove that no recipe can meet them.'
            )
    if any(r.get('status') == 'search_incomplete' for r in formulation.get('unmet', [])):
        explanations['nutrients'] = (
            'Nutrient-level search_incomplete describes a separate nutrient feasibility '
            'diagnosis; '
            'it is not the joint search stopping reason.'
        )
    return explanations


def qualification_lines(summary):
    """Keep model applicability and physical validation distinct from
    feasibility.
    """
    lines = [
        'Planning calculation; physical validation is not established by this report.',
    ]
    for name, status in (summary.get('statuses') or {}).items():
        lines.append(f'{name}: {status}')
    lines.extend((summary.get('status_explanations') or status_explanations(summary)).values())
    ec = summary.get('ec')
    for row in summary.get('solubility') or ():
        ref = row.get('qualification', {}).get('pure_kh2po4')
        if ref:
            relation = 'equal to' if ref['relation'] == 'equal' else ref['relation']
            qualification = row['qualification']
            if 'equivalence_source' in qualification:
                lines.append(
                    f"Tank {row['tank']}, {row['product']}: {relation} the pure KH2PO4 "
                    f"limit of {ref['solution_limit_g_per_l']} g/L solution at 25 C. "
                    f"Equivalence declared by {qualification['equivalence_source']}. "
                    "The limit covers only the single salt."
                )
                continue
            lines.append(
                f"Tank {row['tank']}, {row['product']}: assuming pure salt, the stock is "
                f"{relation} the pure KH2PO4 reference of {ref['solution_limit_g_per_l']} "
                f"g/L solution at {ref['temperature_c']:g} C ({ref['source']}). "
                "This comparison cannot verify the commercial grade or mixture."
            )
    if not ec:
        return lines + ['EC: not evaluated; no estimate or uncertainty interval available.']
    lines.append(f"EC status: {ec.get('status', 'not reported')}")
    said = summary.get('warnings') or ()
    for key in ('reason', 'qualifier'):
        if ec.get(key) and ec[key] not in said:  # a warning already states it once
            lines.append(f"EC {key}: {ec[key]}")
    if ec.get('status') == 'estimated' and ec.get('ec25_ms_cm') is not None:
        lines.append(f"EC25 calculated estimate: {ec['ec25_ms_cm']} mS/cm.")
    if ec.get('status') == 'range':
        low, high = ec['ec25_range_ms_cm']
        lines.append(f'Reported EC range: {low:.2f} to {high:.2f} mS/cm.')
    else:
        lines.append('EC uncertainty interval: not quantified.')
    lines.append(
        f'EC uncertainty components: {_components_text(ec.get("uncertainty_components"))}'
    )
    audit = ec.get('audit') or {}
    for key in ('model', 'chemistrySha256', 'coefficientsSha256'):
        lines.append(f"EC {key}: {audit.get(key, 'not reported')}")
    if ec.get('missing_species'):
        lines.append(_species_text(ec['missing_species']))
    return lines


def _components_text(components):
    """The EC uncertainty components in words, for example "numerical not
    quantified; model not validated".
    """
    if not isinstance(components, dict):
        return 'not reported'
    return '; '.join(
        f'{name} {str(part.get("status", "not reported")).replace("_", " ")}'
        if isinstance(part, dict)
        else f'{name} {part}'
        for name, part in components.items()
    )


def _species_text(species, shown=5):
    """The species with no conductivity value: how many, and the
    largest few with their molality to two significant digits.
    """
    largest = sorted(species, key=lambda s: s['molal'], reverse=True)[:shown]
    names = ', '.join(f'{s["name"]} {s["molal"]:.1e} mol/kg' for s in largest)
    more = f', and {len(species) - shown} more' if len(species) > shown else ''
    return f'Uncovered EC species ({len(species)}), largest: {names}{more}.'


def reagent_amount(candidate):
    """Display a supported liquid volume, otherwise retain the reagent
    mass.
    """
    if candidate['volume_ml_per_batch'] is None:
        if candidate['mass_g_per_batch'] is None:
            return 'Not available'
        return grams(candidate['mass_g_per_batch'])
    return f"{millilitres(candidate['volume_ml_per_batch'])} mL"


def joint_verdict(summary):
    """The joint pH optimizer verdict as one sentence."""
    ph = summary.get('ph') or {}
    joint = (ph.get('selected') or {}).get('joint') or {}
    if not ph.get('selected') and ph.get('unadjusted_ph') is not None:
        return ph.get('message') or ''
    if joint.get('status') == 'sequential':
        return joint['reason']
    if 'chargeTolerance' not in joint:
        return ''
    counts = (
        f' ({joint["iterations"]} iterations, {joint["evaluations"]} evaluations)'
        if 'iterations' in joint and 'evaluations' in joint
        else ''
    )
    first, weighed = ph['unadjusted_ph'], ph.get('mixed_ph')
    if weighed is not None and number(weighed, 2) != number(first, 2):
        # #520: the first recipe and the refitted recipe to weigh differ.
        before = (
            f'Before adjustment: pH {number(weighed, 2)} for the recipe to weigh '
            f'(the first recipe, fitted without the reagent, mixed at pH {number(first, 2)}), '
        )
    else:
        before = f'Before adjustment: pH {number(first, 2)}, '
    missed, inside = target_attainment(summary)
    if missed:
        verdict = f'no, {missed} {_outside(summary)}' + (f', {inside} inside it' if inside else '')
    else:
        verdict = 'yes' + (f', {inside} inside the acceptable range' if inside else '')
    return (
        before + f'target {number(ph["target_ph"], 2)}. '
        f'Search result: {joint["reason"].replace("_", " ")}{counts}. '
        f'Final pH check passed at {number(joint["finalPh"], 5)}. '
        f'Charge check passed: residual {joint["chargeResidual"]:.3g}, '
        f'limit {joint["chargeTolerance"]:.3g}. '
        f'Nutrient targets met: {verdict}.'
    )


def reagent_preparation(summary):
    """Split the total liquid reagent dose into refills at the shared
    injection ratio.
    """
    ph, volumes = summary.get('ph') or {}, summary.get('volumes')
    chosen = ph.get('selected') or {}
    dose = chosen.get('volume_ml_per_batch')
    if (
        summary.get('status') == 'blocked'
        or not volumes
        or dose is None
        or ph.get('direction') == 'none'
    ):
        return None
    total = Fraction(str(volumes['prepared_litres']['A']))
    fill = Fraction(str(volumes['prepared_litres']['acid']))
    if Fraction(str(dose)) > total * 1000:
        return dict(
            status='blocked',
            message='The liquid reagent amount exceeds the available reagent stock volume '
            'at this injection ratio. Do not prepare this stock; use a suitable injection '
            'ratio or reagent and recalculate.',
        )
    fills = -(-total // fill)
    last = total - fill * (fills - 1)
    return dict(
        status='planned',
        injection_ratio=summary['tanks']['injection_ratio'],
        total_stock_litres=float(total),
        fill_litres=float(fill),
        last_fill_litres=float(last),
        fills=fills,
        refills=fills - 1,
        total_dose_ml=dose,
        dose_ml_per_fill=dose * float(fill / total),
        dose_ml_last_fill=dose * float(last / total),
    )


def reagent_preparation_lines(summary):
    """Describe per-fill quantities separately from the total batch
    reagent quantity.
    """
    if summary.get('status') == 'blocked':
        return []
    plan = reagent_preparation(summary)
    if plan is None:
        return []
    if plan['status'] == 'blocked':
        return [plan['message']]
    if diagnostic_reason(summary):
        return []
    lines = [
        f'Total reagent for this batch: {millilitres(plan["total_dose_ml"])} mL.',
        f'Each full fill: add {millilitres(plan["dose_ml_per_fill"])} mL to water '
        f'and make up to {litres(plan["fill_litres"])} L.',
        f'Use {plan["fills"]} {"fill" if plan["fills"] == 1 else "fills"} total '
        f'({plan["refills"]} refills) '
        f'at 1:{number(plan["injection_ratio"])} injection.',
    ]
    if plan['last_fill_litres'] != plan['fill_litres']:
        lines.append(
            f'Final partial fill: add {millilitres(plan["dose_ml_last_fill"])} mL to water '
            f'and make up to {litres(plan["last_fill_litres"])} L.'
        )
    return lines


def reagent_line(summary):
    """The pH reagent line of a report or sheet."""
    ph = summary['ph']
    if summary.get('status') == 'blocked':
        return (
            'Blocked calculation: any reagent quantities are diagnostic only. '
            'Do not prepare this batch; resolve the recorded reasons and recalculate.'
        )
    if ph is None:
        return 'pH was not planned: supply complete water chemistry and pH reagents to plan it.'
    preparation = reagent_preparation(summary)
    if preparation and preparation['status'] == 'blocked':
        return preparation['message']
    chosen = ph['selected']
    if ph.get('direction') == 'none':
        return (
            f'The feed mixes at pH {number(ph["unadjusted_ph"], 2)}, '
            + (
                f'inside the acceptable interval {number(ph["interval"]["low"], 2)} to '
                f'{number(ph["interval"]["high"], 2)}. '
                if ph.get('interval')
                else f'within tolerance of {number(ph["target_ph"], 2)}. '
            )
            + 'No pH reagent is needed.'
        )
    if chosen is None and ph['unadjusted_ph'] is None:
        return (
            f'No pH reagent was planned. {ph["message"]}. Measure the pH after mixing and '
            f'adjust before use.'
        )
    if chosen is None:
        return (
            f'No acceptable pH reagent: the feed mixes at pH {number(ph["unadjusted_ph"], 2)} '
            f'and needs '
            f'{"an acid" if ph["direction"] == "acid" else "a base"} to reach '
            f'{number(ph["target_ph"], 2)}. '
            'See the candidates and their reasons.'
        )
    return (
        f'Add {reagent_amount(chosen)} of {chosen["product"]} '
        f'({chosen["formula"]}) per '
        f'{number(summary["batch_litres"], 0)} L to go from pH {number(ph["mixed_ph"], 2)} to '
        f'{number(ph["target_ph"], 2)}. Add it in steps and measure.'
    )


def limit_rows(s):
    """The declared maximum concentrations as table rows."""
    return [
        (
            row['symbol'],
            number(row['maximumPpm'], 2),
            number(row['analyticalPpm'], 2),
            'n/a' if row['modelledPpm'] is None else number(row['modelledPpm'], 2),
            ('exceeds' if row['decision'] == 'exceeds_limit' else 'within')
            + (' (balancing would change it: review)' if row['balancingChangesDecision'] else ''),
        )
        for row in s['limits']
    ]


def limits_text(s):
    """How the declared maximum concentrations were judged."""
    if not s['limits']:
        return 'No maximum concentrations were declared, so none were checked.'
    return (
        'Limits are decided on the laboratory analysis plus everything added, at the final '
        'volume. '
        'The charge-balanced value is shown for comparison only.'
    )


SOLUBILITY_TEXT = {
    'ok': 'within single-product limit',
    'exceeds': 'above single-product limit',
    'not_checked': 'not checked: no solubility data',
    'not_comparable': 'not comparable on a stock solution basis',
}


def _solubility_source(row):
    if row['limit_g_per_l'] is None:
        return 'no solubility data'
    source_t = row['source_temperature_c']
    evidence = row.get('qualification', {})
    converted = (
        f"converted limit {evidence['solution_limit_g_per_l']:.4g} g/L solution, "
        if 'water_density_g_per_ml' in evidence
        else ''
    )
    return (
        f'{converted}{row["source"]}; {row["basis"]}; '
        + ('source temperature not stated' if source_t is None else f'{source_t:g} °C source')
        + f'; tank {row["tank_temperature_c"]:g} °C'
    )


def solubility_rows(s):
    """The single-product solubility results as table rows."""
    return [
        (
            f'Tank {r["tank"]}',
            r['product'],
            number(r['stock_g_per_l'], 1),
            number(r['limit_g_per_l'], 1),
            SOLUBILITY_TEXT[r['status']],
            _solubility_source(r),
        )
        for r in s['solubility']
    ]


def unchecked_line(s):
    """The products whose solubility could not be checked, as one line."""
    names = [r['product'] for r in s['solubility'] if r['status'] == 'not_checked']
    return (
        (
            'Solubility not checked (no solubility data): ' + ', '.join(names) + '. '
            'Confirm these dissolve with your supplier.'
        )
        if names
        else ''
    )


def rounded_dose_rows(delivered):
    """Product, dose and units shared by the rounded sheet and
    terminal.
    """
    rows = [
        (name, number(mass, 6), 'g dry product')
        for name, mass in delivered['dry_product_grams'].items()
    ]
    rows += [
        (
            row['name'],
            number(row['dose_ml'], 6),
            f'mL stock at {number(row["concentration_g_l"], 6)} g/L',
        )
        for row in delivered['stocks']
    ]
    reagent = delivered['reagent']
    liquid = reagent['volume_ml'] is not None
    rows.append(
        (
            reagent['formula'],
            number(reagent['volume_ml'] if liquid else reagent['grams'], 6),
            'mL liquid reagent' if liquid else 'g dry reagent',
        )
    )
    return rows
