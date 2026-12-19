"""Fluid property backend for water (R718) — the only CoolProp consumer.

All property evaluations in components and cycles go through the
:class:`PropertyBackend` protocol defined here, so a future IF97 or tabulated
backend (in-browser / Rust port) can replace CoolProp without touching the
physics code. No other module in ``r718_cycles`` may import CoolProp directly.

Units are SI throughout: T [K], P [Pa], h [J/kg], s [J/(kg*K)],
rho [kg/m^3], quality x [-].

Quality convention (verified against CoolProp 8.1.0 by probing): CoolProp
returns the sentinel ``Q = -1.0`` for every single-phase state (superheated
vapour *and* subcooled liquid). Quality is only meaningful inside the
saturation dome, so this backend converts any value outside ``[0, 1]`` —
including the ``-1.0`` sentinel — to ``None``. Saturated states requested via
a ``TX``/``PX`` pair keep their exact 0.0 / 1.0.

Every CoolProp failure (out-of-domain input, convergence error, non-finite
result) is wrapped in :class:`PropertyDomainError` with the offending inputs,
so callers can map it to a ``Result`` status instead of crashing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import CoolProp.CoolProp as cp


class PropertyDomainError(ValueError):
    """A property evaluation was outside the backend's valid domain."""

    def __init__(self, message: str, inputs: str = "") -> None:
        self.inputs = inputs
        super().__init__(f"{message} [inputs: {inputs}]" if inputs else message)


@dataclass(frozen=True)
class FluidState:
    """Complete thermodynamic state of (liquid/vapour) water at a point."""

    T_K: float
    P_Pa: float
    h_J_per_kg: float
    s_J_per_kgK: float
    rho_kg_per_m3: float
    x: float | None  # vapour quality; None for single-phase states


def _quality_or_none(raw: float) -> float | None:
    """Map a raw CoolProp quality to ``0..1`` or ``None`` (single-phase)."""
    if math.isfinite(raw) and 0.0 <= raw <= 1.0:
        # Normalise -0.0 / tiny numerical excursions at the dome boundary.
        return min(1.0, max(0.0, raw))
    return None


@lru_cache(maxsize=8192)
def _props_si_cached(output: str, key1: str, value1: float, key2: str, value2: float) -> float:
    return float(cp.PropsSI(output, key1, value1, key2, value2, "Water"))


class PropertyBackend(Protocol):
    """Interface every fluid backend must provide (portability rule)."""

    def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState:
        """Full state from any valid CoolProp input pair (e.g. ``PT``, ``PH``, ``TX``)."""
        ...

    def h(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Specific enthalpy [J/kg] from any valid pair."""
        ...

    def s(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Specific entropy [J/(kg*K)] from any valid pair."""
        ...

    def p(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Pressure [Pa] from any valid pair."""
        ...

    def T(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Temperature [K] from any valid pair."""
        ...

    def rho(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Density [kg/m^3] from any valid pair."""
        ...

    def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None:
        """Vapour quality from any valid pair; ``None`` for single-phase states."""
        ...

    def saturation_pressure(self, T_K: float) -> float:
        """Saturation pressure [Pa] at temperature ``T_K``."""
        ...

    def saturation_temperature(self, P_Pa: float) -> float:
        """Saturation temperature [K] at pressure ``P_Pa``."""
        ...

    def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Speed of sound [m/s] from any valid pair.

        Only single-phase states are supported: PT inputs are phase-checked
        and raise :class:`PropertyDomainError` unless the state is gas
        (a PT state at the saturation boundary must never silently return
        the liquid-branch sound speed).
        """
        ...

    def triple_point_temperature(self) -> float:
        """Triple-point temperature of water [K]."""
        ...

    def critical_temperature(self) -> float:
        """Critical temperature of water [K]."""
        ...


class CoolPropBackend:
    """``PropertyBackend`` backed by CoolProp's built-in water correlation.

    Results are memoised (backend-local cache only; components and cycles
    remain pure functions of their numeric inputs).
    """

    def _eval(self, output: str, key1: str, value1: float, key2: str, value2: float) -> float:
        inputs = f"{output}, {key1}={value1!r}, {key2}={value2!r}, Water"
        for key, value in ((key1, value1), (key2, value2)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise PropertyDomainError(f"non-numeric value for pair key {key!r}", inputs)
            if not math.isfinite(float(value)):
                raise PropertyDomainError(f"non-finite value for pair key {key!r}", inputs)
        try:
            result = _props_si_cached(output, key1, float(value1), key2, float(value2))
        except Exception as exc:  # CoolProp raises ValueError and others
            raise PropertyDomainError(str(exc) or type(exc).__name__, inputs) from exc
        if not math.isfinite(result):
            raise PropertyDomainError("non-finite property result", inputs)
        return result

    def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState:
        return FluidState(
            T_K=self.T(key1, value1, key2, value2),
            P_Pa=self.p(key1, value1, key2, value2),
            h_J_per_kg=self.h(key1, value1, key2, value2),
            s_J_per_kgK=self.s(key1, value1, key2, value2),
            rho_kg_per_m3=self.rho(key1, value1, key2, value2),
            x=self.quality(key1, value1, key2, value2),
        )

    def h(self, key1: str, value1: float, key2: str, value2: float) -> float:
        return self._eval("H", key1, value1, key2, value2)

    def s(self, key1: str, value1: float, key2: str, value2: float) -> float:
        return self._eval("S", key1, value1, key2, value2)

    def p(self, key1: str, value1: float, key2: str, value2: float) -> float:
        return self._eval("P", key1, value1, key2, value2)

    def T(self, key1: str, value1: float, key2: str, value2: float) -> float:
        return self._eval("T", key1, value1, key2, value2)

    def rho(self, key1: str, value1: float, key2: str, value2: float) -> float:
        return self._eval("D", key1, value1, key2, value2)

    def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None:
        return _quality_or_none(self._eval("Q", key1, value1, key2, value2))

    def saturation_pressure(self, T_K: float) -> float:
        return self._eval("P", "T", float(T_K), "Q", 0.0)

    def saturation_temperature(self, P_Pa: float) -> float:
        return self._eval("T", "P", float(P_Pa), "Q", 0.0)

    def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float:
        inputs = f"speed_sound, {key1}={value1!r}, {key2}={value2!r}, Water"
        pair = {key1, key2}
        values = {key1: value1, key2: value2}
        if pair == {"P", "T"}:
            input_type, args = cp.PT_INPUTS, (values["P"], values["T"])
        elif pair == {"P", "Q"}:
            input_type, args = cp.PQ_INPUTS, (values["P"], values["Q"])
        elif pair == {"P", "H"}:
            input_type, args = cp.PH_INPUTS, (values["P"], values["H"])
        elif pair == {"P", "S"}:
            input_type, args = cp.PS_INPUTS, (values["P"], values["S"])
        else:
            raise PropertyDomainError(f"unsupported pair for speed of sound: {key1!r}/{key2!r}", inputs)
        for key, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise PropertyDomainError(f"non-numeric value for pair key {key!r}", inputs)
            if not math.isfinite(float(value)):
                raise PropertyDomainError(f"non-finite value for pair key {key!r}", inputs)
        state = cp.AbstractState("HEOS", "Water")
        try:
            state.update(input_type, float(args[0]), float(args[1]))
            if pair == {"P", "T"} and int(state.phase()) != int(cp.iphase_gas):
                raise PropertyDomainError(
                    f"PT state is not gas (phase={state.phase()!r}); refusing speed of sound", inputs
                )
            result = float(state.speed_sound())
        except PropertyDomainError:
            raise
        except Exception as exc:
            raise PropertyDomainError(str(exc) or type(exc).__name__, inputs) from exc
        if not math.isfinite(result) or result <= 0.0:
            raise PropertyDomainError("non-finite or non-positive speed of sound", inputs)
        return result

    def triple_point_temperature(self) -> float:
        """Triple-point temperature of water [K]."""
        try:
            result = float(cp.PropsSI("Ttriple", "Water"))
        except Exception as exc:
            raise PropertyDomainError(str(exc) or type(exc).__name__, "Ttriple, Water") from exc
        if not math.isfinite(result):
            raise PropertyDomainError("non-finite triple-point temperature", "Ttriple, Water")
        return result

    def critical_temperature(self) -> float:
        """Critical temperature of water [K]."""
        try:
            result = float(cp.PropsSI("Tcrit", "Water"))
        except Exception as exc:
            raise PropertyDomainError(str(exc) or type(exc).__name__, "Tcrit, Water") from exc
        if not math.isfinite(result):
            raise PropertyDomainError("non-finite critical temperature", "Tcrit, Water")
        return result


# Shared default backend instance (stateless apart from its cache).
DEFAULT_BACKEND: PropertyBackend = CoolPropBackend()
