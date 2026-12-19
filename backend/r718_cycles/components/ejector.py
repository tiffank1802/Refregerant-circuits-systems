"""1-D ejector component (homogeneous equilibrium model, HEM).

Constant-pressure mixing model at a single design point. Motive vapour
expands through a nozzle to the suction pressure, mixes with the suction
stream at constant pressure, and the mixture is recompressed in a diffuser.

Assumptions and limitations (Rule #6):
- **HEM assumed; non-equilibrium condensation not modeled.** Both phases
  share one temperature/velocity everywhere; flashing/condensation is in
  thermodynamic equilibrium. Real two-phase ejector flow has nucleation
  delay, shocks and slip that this model cannot represent.
- Steady, one-dimensional flow; adiabatic nozzle/mixing/diffuser.
- Suction stream enters with velocity u_s = 0 (stagnation state). This is
  a documented simplification: a real suction inlet has finite velocity
  and area, which changes the momentum balance.
- Constant efficiencies supplied by the caller (no literature values are
  asserted here, Rule #3): nozzle ``eta_nozzle`` on enthalpy drop, mixing
  ``eta_mix`` as a momentum multiplier, diffuser ``eta_diffuser`` on the
  kinetic-energy recovery (see below).
- No mass-flow choking model for the suction/mixing sections: the
  entrainment ratio w is an input (or solved for by the cycle), so the
  model can return states a real mixing section could not pass.
- **No Mach number is reported.** CoolProp provides no reliable two-phase
  speed of sound (``AbstractState.speed_sound()`` refuses two-phase
  states because it depends on the phase distribution); velocities only.
- The ejector outlet is probably superheated (its static enthalpy
  ``h0_mix`` typically exceeds the saturated-vapour enthalpy at the
  discharge pressure), so a downstream condenser duty includes
  desuperheating — handled by the cycle's condenser balance.
- Throat area is computed from the maximum mass flux ``G = rho*u`` along
  the *isentropic* HEM expansion. ``eta_nozzle`` is **not** applied to
  the throat mass flux: the throat sits upstream of the exit, and the
  HEM sizing convention uses the equilibrium isentropic flux there,
  while ``eta_nozzle`` corrects the exit state/velocity actually used
  for the exit area. The two areas therefore belong to slightly
  different idealisations; treat the throat area as indicative.

Model equations (per unit motive mass flow; w = m_s/m_m):
1. Nozzle: ``h_1s`` = enthalpy at (P_s, s_m); ``h_1 = h_m - eta_nozzle *
   (h_m - h_1s)``; ``u_m = sqrt(2*(h_m - h_1))``.
2. Mixing at ``P_mix = P_s`` with ``u_s = 0``: ``u_mix = eta_mix * u_m /
   (1 + w)``; total enthalpy ``h0_mix = (h_m + w*h_s)/(1 + w)`` (stagnation
   enthalpies); static ``h_mix = h0_mix - u_mix^2/2``. If ``h_mix`` is
   below the saturated-liquid enthalpy at ``P_s`` the point is infeasible.
3. Diffuser: ``h_out_s = h_mix + eta_diffuser * u_mix^2/2``; ``P_out`` is
   the pressure where a state with enthalpy ``h_out_s`` has the mixed
   static entropy ``s_mix`` (found by bracketed bisection using only
   ``(P, H)`` property calls — a direct ``(H, S)`` pressure call is never
   trusted unverified). Actual outlet state: ``(P_out, h0_mix)`` at zero
   velocity (adiabatic diffuser: static = stagnation enthalpy).
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass
from functools import lru_cache

from r718_cycles.props import FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Status

HEM_WARNING = "HEM assumed; non-equilibrium condensation not modeled"

_ROOT_REL_TOL = 1e-12  # log-space width tolerance for the diffuser root find
_ROOT_MAX_ITER = 200
_SCAN_POINTS = 200
_MAX_BRACKET_EXPANSIONS = 60


@dataclass(frozen=True)
class EjectorPoint:
    """One ejector design point. Numeric/state fields are None unless ok."""

    status: Status
    reason: str | None
    warnings: tuple[str, ...] = (HEM_WARNING,)
    # Inputs echoed for downstream sizing (sections) use.
    h_motive_J_per_kg: float | None = None
    P_motive_Pa: float | None = None
    h_suction_J_per_kg: float | None = None
    P_suction_Pa: float | None = None
    w: float | None = None
    s_motive_J_per_kgK: float | None = None
    # Computed point.
    nozzle_exit_state: FluidState | None = None
    mixed_state: FluidState | None = None
    outlet_state: FluidState | None = None
    u_motive_m_per_s: float | None = None
    u_mix_m_per_s: float | None = None
    x_nozzle_exit: float | None = None
    h0_mix_J_per_kg: float | None = None
    h_mix_J_per_kg: float | None = None
    h_out_s_J_per_kg: float | None = None
    s_mix_J_per_kgK: float | None = None
    P_out_Pa: float | None = None
    diffuser_root_iterations: int = 0


@dataclass(frozen=True)
class EjectorSections:
    """Sizing areas for an ok :class:`EjectorPoint` at a motive mass flow."""

    status: Status
    reason: str | None
    warnings: tuple[str, ...] = (HEM_WARNING,)
    throat_area_m2: float | None = None
    nozzle_exit_area_m2: float | None = None
    mixing_area_m2: float | None = None
    nozzle_exit_to_throat_ratio: float | None = None
    mixing_to_throat_ratio: float | None = None
    G_max_kg_per_m2s: float | None = None
    P_throat_Pa: float | None = None
    m_motive_kg_per_s: float | None = None


def _failure(point_status: Status, reason: str) -> EjectorPoint:
    return EjectorPoint(status=point_status, reason=reason)


def _check_numbers(values: dict[str, float]) -> str | None:
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
        if not math.isfinite(float(value)):
            return f"{name} must be finite, got {value!r}"
    return None


def _ejector_point_impl(
    backend: PropertyBackend,
    h_motive_J_per_kg: float,
    P_motive_Pa: float,
    h_suction_J_per_kg: float,
    P_suction_Pa: float,
    w: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
) -> EjectorPoint:
    """Evaluate the ejector at entrainment ratio ``w = m_s/m_m``.

    Motive/suction inputs are stagnation states. Never raises for physics
    reasons: returns ``status="infeasible"`` / ``"out_of_domain"`` with a
    reason instead. Wrong-typed inputs raise ``TypeError``.
    """
    problem = _check_numbers(
        {
            "h_motive_J_per_kg": h_motive_J_per_kg,
            "P_motive_Pa": P_motive_Pa,
            "h_suction_J_per_kg": h_suction_J_per_kg,
            "P_suction_Pa": P_suction_Pa,
            "w": w,
            "eta_nozzle": eta_nozzle,
            "eta_mix": eta_mix,
            "eta_diffuser": eta_diffuser,
        }
    )
    if problem is not None:
        return _failure("infeasible", problem)
    hm, pm = float(h_motive_J_per_kg), float(P_motive_Pa)
    hs, ps = float(h_suction_J_per_kg), float(P_suction_Pa)
    w_f = float(w)
    for name, eta in (
        ("eta_nozzle", eta_nozzle),
        ("eta_mix", eta_mix),
        ("eta_diffuser", eta_diffuser),
    ):
        if not (0.0 < float(eta) <= 1.0):
            return _failure("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    if w_f < 0.0:
        return _failure("infeasible", f"w must be >= 0, got {w_f!r}")
    if pm <= 0.0 or ps <= 0.0:
        return _failure(
            "infeasible", f"pressures must be positive (got P_m={pm!r}, P_s={ps!r})"
        )
    if pm <= ps:
        return _failure(
            "infeasible",
            f"motive pressure must exceed suction pressure (P_m={pm!r} <= P_s={ps!r})",
        )

    try:
        motive_state = backend.state("P", pm, "H", hm)
        s_m = motive_state.s_J_per_kgK
        nozzle_isentropic = backend.state("P", ps, "S", s_m)
        dh_isentropic = hm - nozzle_isentropic.h_J_per_kg
        if dh_isentropic <= 0.0:
            return _failure(
                "infeasible",
                "isentropic nozzle enthalpy drop is non-positive "
                f"(h_m - h_1s = {dh_isentropic!r} J/kg)",
            )
        h_1 = hm - float(eta_nozzle) * dh_isentropic
        u_m = math.sqrt(2.0 * (hm - h_1))
        nozzle_exit = backend.state("P", ps, "H", h_1)

        u_mix = float(eta_mix) * u_m / (1.0 + w_f)
        h0_mix = (hm + w_f * hs) / (1.0 + w_f)
        h_mix = h0_mix - 0.5 * u_mix**2
        saturated_liquid = backend.state("P", ps, "Q", 0.0)
        if h_mix < saturated_liquid.h_J_per_kg:
            return _failure(
                "infeasible",
                "static mixed enthalpy h_mix is below the saturated-liquid "
                f"enthalpy at P_s (h_mix={h_mix!r} < hf(P_s)="
                f"{saturated_liquid.h_J_per_kg!r} J/kg)",
            )
        mixed = backend.state("P", ps, "H", h_mix)
        s_mix = mixed.s_J_per_kgK
        h_out_s = h_mix + float(eta_diffuser) * 0.5 * u_mix**2

        def entropy_residual(p_pa: float) -> float:
            # Single-output call: identical entropy value, ~6x fewer PropsSI calls.
            return backend.s("P", p_pa, "H", h_out_s) - s_mix

        # Bracket P_out: residual >= 0 at P_s, decreasing in P.
        iterations = 0
        lo = ps
        if abs(entropy_residual(lo)) <= 1e-9 * max(1.0, abs(s_mix)):
            p_out = lo
        else:
            hi = pm
            expansions = 0
            while entropy_residual(hi) > 0.0:
                hi *= 2.0
                expansions += 1
                if expansions > _MAX_BRACKET_EXPANSIONS:
                    return _failure(
                        "out_of_domain",
                        "could not bracket the diffuser outlet pressure "
                        f"(residual still positive at P={hi!r} Pa)",
                    )
            log_lo, log_hi = math.log(lo), math.log(hi)
            for iterations in range(1, _ROOT_MAX_ITER + 1):
                log_mid = 0.5 * (log_lo + log_hi)
                if entropy_residual(math.exp(log_mid)) > 0.0:
                    log_lo = log_mid
                else:
                    log_hi = log_mid
                if log_hi - log_lo <= _ROOT_REL_TOL:
                    break
            p_out = math.exp(0.5 * (log_lo + log_hi))
        outlet = backend.state("P", p_out, "H", h0_mix)
    except PropertyDomainError as exc:
        return _failure("out_of_domain", str(exc))

    return EjectorPoint(
        status="ok",
        reason=None,
        h_motive_J_per_kg=hm,
        P_motive_Pa=pm,
        h_suction_J_per_kg=hs,
        P_suction_Pa=ps,
        w=w_f,
        s_motive_J_per_kgK=s_m,
        nozzle_exit_state=nozzle_exit,
        mixed_state=mixed,
        outlet_state=outlet,
        u_motive_m_per_s=u_m,
        u_mix_m_per_s=u_mix,
        x_nozzle_exit=nozzle_exit.x,
        h0_mix_J_per_kg=h0_mix,
        h_mix_J_per_kg=h_mix,
        h_out_s_J_per_kg=h_out_s,
        s_mix_J_per_kgK=s_mix,
        P_out_Pa=p_out,
        diffuser_root_iterations=iterations,
    )


@lru_cache(maxsize=50000)
def ejector_point(
    backend: PropertyBackend,
    h_motive_J_per_kg: float,
    P_motive_Pa: float,
    h_suction_J_per_kg: float,
    P_suction_Pa: float,
    w: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
) -> EjectorPoint:
    """Memoised public entry point (see ``_ejector_point_impl`` for the model).

    The 40-point w scan is shared across sweep grid points with the same
    (motive, suction) stagnation states, so caching exact float-input
    calls (bounded, results immutable) avoids recomputation; returned
    values are identical to the uncached computation.
    """
    return _ejector_point_impl(
        backend, h_motive_J_per_kg, P_motive_Pa, h_suction_J_per_kg,
        P_suction_Pa, w, eta_nozzle, eta_mix, eta_diffuser,
    )


# Sizing lives in its own module (file-size rule); re-exported here so
# ``from r718_cycles.components.ejector import ejector_sections`` works.
from r718_cycles.components.ejector_sections import EjectorSections, ejector_sections  # noqa: E402

__all__ = [
    "HEM_WARNING",
    "EjectorPoint",
    "EjectorSections",
    "ejector_point",
    "ejector_sections",
]

