# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The exact sensitivity solve gives the exact rational solution, bit for bit.

Audit 2026-12-02, issue #411: the Fraction elimination dominated a batch (69 percent of a
Strawberry batch on RO water). Any exact method has the same rational answer, so the faster
integer elimination must return exactly what the Fraction elimination returned.
"""

import contextlib
from dataclasses import replace
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

from flahax import DeliveryError
from flahax import joint_sensitivity
from flahax.batch_cli import main
from flahax.joint_sensitivity import _exact_linear, _solve_integer, equilibrium_charge_gradient
from tests import test_joint_problem_contract as contract


def reference_solution(matrix, rhs):
    """The Fraction Gauss-Jordan elimination the library used before #411."""
    n = len(matrix)
    count = len(rhs[0])
    rows = [[*map(F, row), *map(F, values)] for row, values in zip(matrix, rhs)]
    for k in range(n):
        pivot = next((i for i in range(k, n) if rows[i][k]), None)
        if pivot is None:
            return None
        rows[k], rows[pivot] = rows[pivot], rows[k]
        rows[k] = [x / rows[k][k] for x in rows[k]]
        for i in range(n):
            if i != k and rows[i][k]:
                factor = rows[i][k]
                rows[i] = [a - factor * b for a, b in zip(rows[i], rows[k])]
    return [[rows[i][n + c] for c in range(count)] for i in range(n)]


def random_system(rng, n, count, sparsity):
    matrix = [
        [
            F(rng.randint(-9, 9), rng.choice((1, 2, 3, 7, 1024)))
            if rng.random() > sparsity
            else F(0)
            for _ in range(n)
        ]
        for _ in range(n)
    ]
    rhs = [[F(rng.randint(-9, 9), rng.choice((1, 5, 64))) for _ in range(count)] for _ in range(n)]
    return matrix, rhs


class ExactSolveTests(unittest.TestCase):
    def test_the_integer_solve_equals_the_fraction_elimination_on_random_systems(self):
        rng = random.Random(411)
        checked = 0
        for n in (1, 2, 3, 5, 8, 13):
            for sparsity in (0.0, 0.5, 0.8):
                matrix, rhs = random_system(rng, n, 3, sparsity)
                expected = reference_solution(matrix, rhs)
                with self.subTest(n=n, sparsity=sparsity):
                    if expected is None:
                        with self.assertRaises(DeliveryError):
                            _exact_linear(matrix, rhs)
                    else:
                        self.assertEqual(_exact_linear(matrix, rhs), expected)
                        checked += 1
        self.assertGreater(checked, 8)

    def test_a_system_needing_a_row_swap_is_solved(self):
        matrix = [[F(0), F(2)], [F(3), F(1)]]
        self.assertEqual(_exact_linear(matrix, [[F(4)], [F(7)]]), [[F(5, 3)], [F(2)]])

    def test_the_integer_solve_returns_numerators_over_one_determinant(self):
        solutions, determinant = _solve_integer([[2, 1], [1, 3]], [[3], [5]])
        self.assertEqual([F(y, determinant) for y in solutions[0]], [F(4, 5), F(7, 5)])
        self.assertTrue(all(isinstance(y, int) for y in solutions[0]))

    def test_a_singular_integer_system_is_refused_by_name(self):
        with self.assertRaises(DeliveryError) as raised:
            _solve_integer([[1, 2], [2, 4]], [[1], [2]])
        self.assertEqual(raised.exception.code, 'unresolved_sensitivity')

    def test_a_solution_that_does_not_satisfy_the_system_is_refused(self):
        # Fault injection: every sum is one too large, so the verification must catch it.
        with mock.patch.object(
            joint_sensitivity, 'sum', lambda values: sum(list(values)) + 1, create=True
        ):
            with self.assertRaises(DeliveryError) as raised:
                _solve_integer([[2, 1], [1, 3]], [[3], [5]])
        self.assertEqual(raised.exception.code, 'unresolved_sensitivity')

    def test_inexact_inputs_cannot_claim_an_exact_solution(self):
        with self.assertRaises(DeliveryError):
            _exact_linear([[0.3]], [[0.7]])

    def test_rows_with_a_common_factor_do_not_change_the_solution(self):
        plain = _solve_integer([[2, 1], [1, 3]], [[3], [5]])
        scaled = _solve_integer([[2000, 1000], [1, 3]], [[3000], [5]])
        self.assertEqual(
            [F(y, plain[1]) for y in plain[0][0]], [F(y, scaled[1]) for y in scaled[0][0]]
        )


class GradientBitIdentityTests(unittest.TestCase):
    """Recorded from the Fraction implementation before #411."""

    RECORDED = (
        ({}, 0, ('0x1.a3436bd45c81ap-9', '-0x1.2447b08b909d0p-6')),
        ({'salt': 0.3}, 0.05, ('0x1.a30d6c92b9020p-9', '-0x1.246d5f1aa42d3p-6')),
        ({'salt': 1.2}, 0.4, ('0x1.a30c76527a162p-9', '-0x1.246e0af3462f4p-6')),
    )

    def test_each_recorded_gradient_is_the_same_float_bit_for_bit(self):
        problem = contract.JointContractTests().problem()
        for doses, reagent, expected in self.RECORDED:
            with self.subTest(doses=doses, reagent=reagent):
                state = problem.evaluate(doses, reagent)
                got = equilibrium_charge_gradient(problem, state)
                self.assertEqual(tuple(x.hex() for x in got), expected)


def state_key(state):
    eq = state['equilibrium']
    return repr(
        (
            eq.ionic_strength,
            eq.water_activity,
            sorted(eq.species.items()),
            sorted(eq.totals.items()),
            sorted(eq.activities.items()),
        )
    )


class GradientReuseTests(unittest.TestCase):
    """#414: the search asks again for an equilibrium it has already differentiated."""

    def test_a_batch_differentiates_each_distinct_equilibrium_once(self):
        real = joint_sensitivity._charge_gradient
        keys = []

        def spy(problem, state):
            keys.append(state_key(state))
            return real(problem, state)

        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            argv = [
                '--formula',
                'Strawberry Drip Irrigation (schundler.com)',
                '--water',
                'ro',
                '--volume',
                '100',
                '--output',
                str(Path(folder) / 'batch'),
            ]
            with mock.patch.object(joint_sensitivity, '_charge_gradient', spy):
                self.assertEqual(main(argv), 0)
        self.assertGreater(len(keys), 20)
        self.assertEqual(len(keys), len(set(keys)))

    def test_a_gradient_is_remembered_only_inside_a_search_and_only_for_the_same_problem(self):
        problem = contract.JointContractTests().problem()
        state = problem.evaluate({'salt': 0.3}, 0.05)
        again = problem.evaluate({'salt': 0.3}, 0.05)
        other = replace(problem, final_volume_litres=100, solvent_mass_kg=80)
        real = joint_sensitivity._charge_gradient
        with mock.patch.object(joint_sensitivity, '_charge_gradient', wraps=real) as counted:
            equilibrium_charge_gradient(problem, state)
            equilibrium_charge_gradient(problem, again)
            self.assertEqual(counted.call_count, 2)
            with joint_sensitivity.shared_gradients():
                first = equilibrium_charge_gradient(problem, state)
                second = equilibrium_charge_gradient(problem, again)
                self.assertEqual(counted.call_count, 3)
                self.assertEqual(first, second)
                second.append(0.0)
                self.assertEqual(equilibrium_charge_gradient(problem, state), first)
                equilibrium_charge_gradient(other, other.evaluate({'salt': 0.3}, 0.05))
                self.assertEqual(counted.call_count, 4)
            equilibrium_charge_gradient(problem, state)
            self.assertEqual(counted.call_count, 5)
            with (
                joint_sensitivity.shared_gradients(),
                mock.patch.object(joint_sensitivity, '_SHARED_LIMIT', 0),
            ):
                equilibrium_charge_gradient(problem, state)
                equilibrium_charge_gradient(problem, state)
                self.assertEqual(counted.call_count, 7)


if __name__ == '__main__':
    unittest.main()
