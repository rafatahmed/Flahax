# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_grower_outputs test modules (Grower outputs)."""

import unittest
from flahax import (
    VolumeLitres,
    catalogue_ph_reagents,
    load_library,
    plan_fertilizer_workflow,
)
from tests.catalogue_history import historical_catalogue


# The 33c5df2 catalogue products and formulas (Chilli (maximumyield),
# Potassium Chloride, ...).
with historical_catalogue():
    LIBRARY = load_library()


PRODUCTS = LIBRARY['salts']


BY_NAME = {p['name']: p for p in PRODUCTS}


FORMULAS = {f['name']: f['targets'] for f in LIBRARY['formulas']}


# The packaged catalogue (Flaha Agri Tech Analysis Ver 0.0), for tests
# re-enabled on it.
PACKAGED = load_library()


PACKAGED_PRODUCTS = PACKAGED['salts']


PACKAGED_FORMULAS = {f['name']: f['targets'] for f in PACKAGED['formulas']}


ACIDS = [
    dict(
        id=f'{f}-example',
        name=f'{f} example',
        source='EXAMPLE GRADE',
        revision='1',
        recordedAt='2026-10-22T00:00:00Z',
        chemicalFormula=f,
        massFraction=m,
        densityKgPerL=d,
    )
    for f, m, d in (('HNO3', 0.60, 1.37), ('H3PO4', 0.75, 1.58))
]


RO = dict(
    water_totals={},
    water_mass_kg=1000,
    water_analysis_id='RO',
    carbon_boundary='closed',
    temperature_c=25,
    phases=[],
)


# Yara p. 65: the twelve "No" pairs.
MAGNESIUM_PHOSPHATE = {
    frozenset({'Phos. acid', 'KRISTA-MgS'}),
    frozenset({'KRISTA-MKP', 'KRISTA-MgS'}),
    frozenset({'KRISTA-MAP', 'KRISTA-MAG'}),
    frozenset({'KRISTA-MAP', 'KRISTA-MgS'}),
    frozenset({'KRISTA-MKP', 'KRISTA-MAG'}),
    frozenset({'Phos. acid', 'KRISTA-MAG'}),
}


PAGE_65_NO = {
    frozenset(pair)
    for pair in (
        ('CALCINIT', 'KRISTA-SOP'),
        ('CALCINIT', 'KRISTA-MKP'),
        ('CALCINIT', 'KRISTA-MAP'),
        ('CALCINIT', 'Phos. acid'),
        ('CALCINIT', 'AS'),
        ('CALCINIT', 'KRISTA-MgS'),
        ('KRISTA-MAG', 'KRISTA-MKP'),
        ('KRISTA-MAG', 'KRISTA-MAP'),
        ('KRISTA-MAG', 'Phos. acid'),
        ('KRISTA-MgS', 'KRISTA-MKP'),
        ('KRISTA-MgS', 'KRISTA-MAP'),
        ('KRISTA-MgS', 'Phos. acid'),
    )
}


def rows(*pairs):
    return [dict(id=BY_NAME[n]['id'], name=n, gramsPerLitre=g) for n, g in pairs]


def workflow(formula, products=ACIDS, library=None):
    library = library or LIBRARY
    return plan_fertilizer_workflow(
        library['salts'],
        {f['name']: f['targets'] for f in library['formulas']}[formula],
        {},
        5.8,
        final_volume=VolumeLitres(1000),
        equilibrium=RO,
        ph_adjustment=dict(
            products=products + catalogue_ph_reagents(), maximum_reagent_volume_litres=5
        ),
    )


class IncidentalAssessmentCase(unittest.TestCase):
    """One assessment of untargeted nutrients: recommend's ammonium
    allowance, with each source named (#92).
    """

    TOMATO = 'Tomato (Howard Resh)'

    NITRIC = dict(products=[ACIDS[0]], maximum_reagent_volume_litres=5)

    @staticmethod
    def row(recommendation, symbol='N_NH4'):
        return next(r for r in recommendation['incidentalContributions'] if r['symbol'] == symbol)
