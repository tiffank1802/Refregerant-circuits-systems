"""Compressor component: steady adiabatic compression at constant
isentropic efficiency.

Assumptions (documented per Rule #6):
- Steady flow, adiabatic (no heat loss to surroundings).
- Negligible kinetic and potential energy changes across the component.
- Constant isentropic efficiency ``eta_is`` across the operating point,
  defined as ``eta_is = (h2s - h1) / (h2 - h1)`` where state ``2s`` is the
  isentropic endpoint at discharge pressure. Hence
  ``h2 = h1 + (h2s - h1) / eta_is``.
- No pressure drop inside the component: suction and discharge states are
  evaluated exactly at the given pressures.
- The value of ``eta_is`` is supplied by the caller; this module asserts no
  literature value (Rule #3).

The component is a pure function: numeric/property inputs in, state out, no
I/O and no global state (portability rule).
"""

from __future__ import annotations

import math

from r718_cycles.props import FluidState, PropertyBackend


def compress(
    backend: PropertyBackend,
    suction: FluidState,
    discharge_pressure_Pa: float,
    eta_is: float,
) -> FluidState:
    """Compress ``suction`` to ``discharge_pressure_Pa`` at ``eta_is``.

    Raises:
        TypeError: if ``eta_is``/``discharge_pressure_Pa`` is not a real number.
        ValueError: if ``eta_is`` is outside ``(0, 1]`` or the discharge
            pressure is not positive and finite.
        PropertyDomainError: propagated from the backend for states outside
            its valid domain.
    """
    if isinstance(eta_is, bool) or not isinstance(eta_is, (int, float)):
        raise TypeError(f"eta_is must be a real number, got {type(eta_is).__name__}")
    if isinstance(discharge_pressure_Pa, bool) or not isinstance(
        discharge_pressure_Pa, (int, float)
    ):
        raise TypeError(
            "discharge_pressure_Pa must be a real number, "
            f"got {type(discharge_pressure_Pa).__name__}"
        )
    if not math.isfinite(float(eta_is)) or not (0.0 < float(eta_is) <= 1.0):
        raise ValueError(f"eta_is must lie in (0, 1], got {eta_is!r}")
    if not math.isfinite(float(discharge_pressure_Pa)) or discharge_pressure_Pa <= 0.0:
        raise ValueError(
            f"discharge_pressure_Pa must be positive and finite, got {discharge_pressure_Pa!r}"
        )

    eta = float(eta_is)
    p2 = float(discharge_pressure_Pa)
    isentropic = backend.state("P", p2, "S", suction.s_J_per_kgK)
    h2 = suction.h_J_per_kg + (isentropic.h_J_per_kg - suction.h_J_per_kg) / eta
    return backend.state("P", p2, "H", h2)


def specific_work_J_per_kg(suction: FluidState, discharge: FluidState) -> float:
    """Specific compressor work ``h2 - h1`` [J/kg] (assumptions as module docstring)."""
    return discharge.h_J_per_kg - suction.h_J_per_kg
