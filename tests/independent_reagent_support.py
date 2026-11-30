# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Shared helpers for the test_independent_reagent_capacity test modules.

Independent reagent capacity.
"""

import unittest
from flahax.batch_request import BatchOptions, run_batch


class IndependentReagentCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = run_batch(
            BatchOptions(
                water='ro',
                formula='DEFAULT',
                tank_litres={'A': 100, 'B': 100, 'acid': 10},
                ratio=100,
                mode='fill',
            )
        )
