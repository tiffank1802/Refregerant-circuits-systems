"""Ejector section sizing for an evaluated ``EjectorPoint``.

See ``components/ejector.py`` for the model, assumptions and limitations.
This module is split out only to keep files small; ``ejector.py``
re-exports ``ejector_sections`` for convenience.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass
from typing import TYPE_CHECKING

# Duplicated literal (not imported) to avoid a circular import with
# ejector.py, which re-exports this module at its bottom.
HEM_WARNING = "HEM assumed; non-equilibrium condensation not modeled"

from r718_cycles.props import PropertyBackend, PropertyDomainError
from r718_cycles.types import Status

if TYPE_CHECKING:  # runtime import would be circular (ejector re-exports this module)
    from r718_cycles.components.ejector import EjectorPoint

_SCAN_POINTS = 200
_REL_TOL = 1e-12  # log(P) width tolerance for the golden-section refinement
_MAX_ITER = 200


@dataclass(frozen=True)
class EjectorSections:
    """Sizing areas for an ok ejector point at a motive mass flow."""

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


def ejector_sections(
    backend: PropertyBackend, point: EjectorPoint, m_motive_kg_per_s: float
) -> EjectorSections:
    """Section areas for an ok ejector point at motive mass flow ``m_motive``.

    Throat area from the HEM maximum mass flux along the isentropic
    expansion (``eta_nozzle`` is not applied there — see the module
    docstring of ``components/ejector.py``); exit area from the actual
    nozzle-exit state; mixing area from the mixed static state. Areas
    scale linearly with mass flow.
    """
    if isinstance(m_motive_kg_per_s, bool) or not isinstance(
        m_motive_kg_per_s, numbers.Real
    ):
        raise TypeError(
            f"m_motive_kg_per_s must be a real number, got {type(m_motive_kg_per_s).__name__}"
        )
    if (
        point.status != "ok"
        or point.nozzle_exit_state is None
        or point.mixed_state is None
        or point.u_motive_m_per_s is None
        or point.u_mix_m_per_s is None
        or point.s_motive_J_per_kgK is None
        or point.h_motive_J_per_kg is None
        or point.P_motive_Pa is None
        or point.P_suction_Pa is None
        or point.w is None
    ):
        return EjectorSections(
            status="infeasible",
            reason=f"ejector point is not ok (status={point.status!r}, reason={point.reason!r})",
        )
    m_m = float(m_motive_kg_per_s)
    if not math.isfinite(m_m) or m_m <= 0.0:
        return EjectorSections(
            status="infeasible",
            reason=f"m_motive_kg_per_s must be positive and finite, got {m_m!r}",
        )

    hm, pm, ps = point.h_motive_J_per_kg, point.P_motive_Pa, point.P_suction_Pa
    s_m = point.s_motive_J_per_kgK

    def mass_flux(p_pa: float) -> float:
        # Single-output calls: identical h/rho values, fewer PropsSI calls.
        dh = hm - backend.h("P", p_pa, "S", s_m)
        if dh <= 0.0:
            return 0.0
        return backend.rho("P", p_pa, "S", s_m) * math.sqrt(2.0 * dh)

    try:
        log_ps, log_pm = math.log(ps), math.log(pm)
        scan_p = [
            math.exp(log_ps + i * (log_pm - log_ps) / (_SCAN_POINTS - 1))
            for i in range(_SCAN_POINTS)
        ]
        scan_g = [mass_flux(p) for p in scan_p]
    except PropertyDomainError as exc:
        return EjectorSections(status="out_of_domain", reason=str(exc))
    best_idx = max(range(_SCAN_POINTS), key=lambda i: scan_g[i])
    if best_idx == 0 or best_idx == _SCAN_POINTS - 1:
        return EjectorSections(
            status="infeasible",
            reason=(
                "HEM throat mass-flux maximum is not interior to the "
                f"pressure range [P_s, P_m] (scan maximum at index {best_idx})"
            ),
        )

    # Golden-section refinement on log(P) within the neighbouring scan cells.
    try:
        a, b = math.log(scan_p[best_idx - 1]), math.log(scan_p[best_idx + 1])
        inv_phi = (math.sqrt(5.0) - 1.0) / 2.0
        c = b - inv_phi * (b - a)
        d = a + inv_phi * (b - a)
        fc, fd = mass_flux(math.exp(c)), mass_flux(math.exp(d))
        for _ in range(_MAX_ITER):
            if b - a <= _REL_TOL:
                break
            if fc < fd:
                a, c, fc = c, d, fd
                d = a + inv_phi * (b - a)
                fd = mass_flux(math.exp(d))
            else:
                b, d, fd = d, c, fc
                c = b - inv_phi * (b - a)
                fc = mass_flux(math.exp(c))
        p_throat = math.exp(0.5 * (a + b))
        g_max = mass_flux(p_throat)
    except PropertyDomainError as exc:
        return EjectorSections(status="out_of_domain", reason=str(exc))
    if g_max <= 0.0 or not math.isfinite(g_max):
        return EjectorSections(
            status="infeasible", reason=f"non-positive throat mass flux G_max={g_max!r}"
        )

    a_throat = m_m / g_max
    a_exit = m_m / (point.nozzle_exit_state.rho_kg_per_m3 * point.u_motive_m_per_s)
    a_mix = m_m * (1.0 + point.w) / (point.mixed_state.rho_kg_per_m3 * point.u_mix_m_per_s)
    return EjectorSections(
        status="ok",
        reason=None,
        throat_area_m2=a_throat,
        nozzle_exit_area_m2=a_exit,
        mixing_area_m2=a_mix,
        nozzle_exit_to_throat_ratio=a_exit / a_throat,
        mixing_to_throat_ratio=a_mix / a_throat,
        G_max_kg_per_m2s=g_max,
        P_throat_Pa=p_throat,
        m_motive_kg_per_s=m_m,
    )
