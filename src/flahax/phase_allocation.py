# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Explicit phase-mass allocation records for equilibrium reference
cases.
"""

from __future__ import annotations
from dataclasses import dataclass

from .delivery_contracts import DeliveryError
from .inputs import finite


@dataclass(frozen=True, slots=True)
class PhaseAllocation:
    """Moles of one solid phase before and after equilibrium."""

    phase: str
    initial_moles: float
    final_moles: float
    delta_moles: float

    @property
    def dissolved_moles(self) -> float:
        """Moles of the phase that dissolved."""
        return max(0.0, self.delta_moles)

    @property
    def precipitated_moles(self) -> float:
        """Moles of the phase that precipitated."""
        return max(0.0, -self.delta_moles)


def phase_allocation(phase: str, initial_moles: float, final_moles: float) -> PhaseAllocation:
    """Record a phase result; positive delta means dissolution to
    aqueous phase.
    """
    if not isinstance(phase, str) or not phase.strip():
        raise DeliveryError("invalid_value", "phase is required")
    if not all(finite(v) and v >= 0 for v in (initial_moles, final_moles)):
        raise DeliveryError("out_of_range", "phase moles must be finite and non-negative")
    return PhaseAllocation(phase, initial_moles, final_moles, initial_moles - final_moles)
