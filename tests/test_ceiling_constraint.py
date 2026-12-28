# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""#68: binding ceilings are met as constraints, and NNLS optimality
is tested per column.
"""

import unittest

from flahax import load_library, recommend
from flahax.engine import CEILING_MARGIN, CEILING_TOLERANCE, _fit_within, nnls
from tests.catalogue_history import historical_catalogue

# Generic Grow (maximumyield) is a formula of the 33c5df2 catalogue.
with historical_catalogue():
    LIBRARY = load_library()
SALTS = LIBRARY["salts"]
# Generic Grow needs more ammonium than this explicitly requested
# fraction permits.
GROW = next(f for f in LIBRARY["formulas"] if f["name"] == "Generic Grow (maximumyield)")


def final(result, symbol):
    return next((row["final"] for row in result["rows"] if row["symbol"] == symbol), 0.0)


class NnlsOptimalityTests(unittest.TestCase):
    def test_a_large_row_does_not_hide_a_small_column(self):
        # The second column's dual weight (1e-8) was below the old
        # global tolerance 10 max(m, n) eps |A| |b| (about 4.4e-7), so
        # NNLS stopped with x2 = 0.
        x = nnls([[1e4, 0.0], [0.0, 1e-4]], [1e4, 1e-4])
        self.assertAlmostEqual(x[0], 1.0, places=12)
        self.assertAlmostEqual(x[1], 1.0, places=9)

    def test_scale_invariance_is_kept(self):
        # #36: a problem scaled by 1e-8 has the same solution.
        for scale in (1.0, 1e-8, 1e8):
            x = nnls([[scale, scale], [scale, -scale], [0.0, scale]], [2 * scale, 0.0, scale])
            self.assertAlmostEqual(x[0], 1.0, places=10, msg=scale)
            self.assertAlmostEqual(x[1], 1.0, places=10, msg=scale)


class CoupledCeilingTests(unittest.TestCase):
    def test_projection_with_two_caps(self):
        # K and Ca each have a single 10% source. The objective is
        # (x-1)^2 + (y-1)^2. Project (1, 1) onto the S boundary.
        # In the first case Mg touches it, in the second Mg is slack.
        for a, b, c, d, limit in [(4, 2, 3, 3, 50), (7, 12, 3, 7, 100)]:
            salts = [
                dict(id=1, name='A', formula='blend', elements=dict(K=10, Mg=a, S=c)),
                dict(id=2, name='B', formula='blend', elements=dict(Ca=10, Mg=b, S=d)),
            ]
            step = (c + d - 5 * (1 - CEILING_MARGIN)) / (c * c + d * d)
            for pool, caps in [
                (salts, {'Mg': limit, 'S': 50}),
                (salts[::-1], {'S': 50, 'Mg': limit}),
            ]:
                with self.subTest(caps=caps, first=pool[0]['name']):
                    result = recommend(pool, {'K': 100, 'Ca': 100}, maximum_concentrations=caps)
                    self.assertEqual(result['limitViolations'], [])
                    self.assertAlmostEqual(final(result, 'K'), 100 * (1 - c * step), places=7)
                    self.assertAlmostEqual(final(result, 'Ca'), 100 * (1 - d * step), places=7)

    def test_both_limits_bind_at_the_intersection(self):
        # Symmetry forces equal doses and both independent constraints bind.
        salts = [dict(elements=dict(K=10, Mg=4, S=1)), dict(elements=dict(Ca=10, Mg=1, S=4))]
        result = _fit_within(salts, {'K': 100, 'Ca': 100}, {}, 0, {'Mg': 25, 'S': 25})
        for dose in result['grams']:
            self.assertAlmostEqual(dose, 0.5 * (1 - CEILING_MARGIN), places=10)

    def test_tied_caps_at_zero_dose(self):
        # Both constraints block the first source at x = (1-margin)/3.
        # Moving toward y > 0 along the S boundary only increases loss.
        salts = [dict(elements=dict(K=10, Mg=6, S=3)), dict(elements=dict(Ca=10, Mg=4, S=11))]
        result = _fit_within(salts, {'K': 100, 'Ca': 100}, {}, 0, {'Mg': 20, 'S': 10})
        self.assertAlmostEqual(result['grams'][0], (1 - CEILING_MARGIN) / 3)
        self.assertEqual(result['grams'][1], 0)

    def test_weighted_fit_with_water_and_redundant_limits(self):
        # Both sources supply equal Mg and twice as much S. Water
        # leaves 1 g/L less the margin. Weighting K by two makes
        # the Ca deficit four times the K deficit.
        salts = [dict(elements=dict(K=10, Mg=1, S=2)), dict(elements=dict(Ca=10, Mg=1, S=2))]
        result = _fit_within(
            salts,
            {'K': 100, 'Ca': 100},
            {'Mg': 5, 'S': 10},
            0,
            {'Mg': 15, 'S': 30},
            row_weights={'K': 2},
        )
        deficit = (1 + 1.5 * CEILING_MARGIN) / 5
        self.assertAlmostEqual(result['grams'][0], 1 - deficit)
        self.assertAlmostEqual(result['grams'][1], 1 - 4 * deficit)

    def test_numerical_failures_do_not_return_uncertified_doses(self):
        from unittest.mock import patch
        from flahax import engine

        with self.assertRaisesRegex(engine.InputError, 'Dependent nutrient ceiling'):
            engine._ceiling_face([[1]], [1], [[0]], [1], [0])
        with self.assertRaisesRegex(engine.InputError, 'Dependent nutrient fit'):
            engine._ceiling_face([[1, 0], [1, 0]], [1, 1], [], [], [0, 1])
        with (
            patch.object(engine, 'lstsq', return_value=[0.25]),
            self.assertRaisesRegex(engine.InputError, 'stationarity'),
        ):
            engine._coupled_fit([[1]], [1], [[1], [1]], [0.5, 0.75])
        with (
            patch.object(engine, '_coupled_fit', return_value=[1]),
            self.assertRaisesRegex(engine.InputError, 'hard limit'),
        ):
            _fit_within(
                [dict(elements=dict(K=10, Mg=1, S=1))], {'K': 100}, {}, 0, {'Mg': 1, 'S': 2}
            )


class CeilingConstraintTests(unittest.TestCase):
    def test_binding_ammonium_limit_lands_on_its_aim(self):
        result = recommend(SALTS, GROW["targets"], {}, max_ammonium_fraction=0.10)
        limit = result["ammoniumLimit"]["mgPerL"]
        self.assertTrue(any(miss["bindingLimits"] == ["N_NH4"] for miss in result["unmetTargets"]))
        self.assertAlmostEqual(
            final(result, "N_NH4"),
            limit * (1 - CEILING_MARGIN),
            delta=2 * CEILING_TOLERANCE * limit,
        )
        self.assertLessEqual(final(result, "N_NH4"), limit)

    def test_result_does_not_depend_on_the_starting_point(self):
        # The old 1024-weight penalty fixed doses only to ~4e-3 g/L, so
        # warm and cold starts disagreed. Compare nutrient fit:
        # equivalent allocations are allowed.
        limit = recommend(SALTS, GROW["targets"], {}, max_ammonium_fraction=0.10)["ammoniumLimit"][
            "mgPerL"
        ]
        cold = _fit_within(SALTS, GROW["targets"], {}, 0.0, {"N_NH4": limit})
        warm = _fit_within(
            SALTS,
            GROW["targets"],
            {},
            0.0,
            {"N_NH4": limit},
            x0=[g * 1.5 + 0.01 for g in cold["grams"]],
        )
        self.assertAlmostEqual(cold["loss"], warm["loss"], places=10)
        for row in cold["rows"]:
            if row["target"] is not None and row["target"] > 0:
                self.assertAlmostEqual(row["final"], final(warm, row["symbol"]), places=6)
        self.assertLessEqual(final(warm, "N_NH4"), limit)


if __name__ == "__main__":
    unittest.main()
