"""Optimisation of the intermediate pressure for the two-stage cycles.

``optimize_P_int`` maximises COP over ``P_int_Pa`` for
``two_stage_flash_tank`` and ``two_stage_intercooler``, strictly inside
``(P_evap, P_cond)``, searching over ``log(P_int)`` with a bounded scalar
method (SciPy — confined to this module; no pandas anywhere here).

All other parameters (``eta_is`` and, for the intercooler cycle,
``T_int_out_K``/``T_sink_K``) are fixed by the caller via ``params``; any
``P_int_Pa`` the caller passes is overwritten by the search.

Robustness contract:
- The objective is first evaluated on a coarse log-spaced grid (25 interior
  points; grid point #13 is exactly the geometric mean). Only points whose
  cycle call returns ``status == "ok"`` are kept. Infeasible points are
  *excluded* — never converted into a penalty COP and never raised.
- If fewer than 3 grid points are ok, the result is
  ``status="infeasible"`` with a reason (including per-status counts).
- If grid point #13 (geometric mean) is not ok, ``cop_geometric_mean`` and
  ``relative_gain_vs_geometric_mean`` are ``None``; optimisation proceeds.
- The bounded search runs on the bracket around the best ok grid point.
  For the intercooler cycle, the feasibility-boundary pressure
  ``Psat(T_int_out_K)`` (where ``T_int_out_K == Tsat(P_int)``) is evaluated
  as an extra candidate when it lies inside the bounds, because the
  optimum can sit exactly on that boundary; ``at_feasibility_boundary``
  records whether that candidate won.
- Physics problems never raise. Wrong-typed parameters propagate as
  ``TypeError`` from the cycles, and an unsupported ``cycle_id`` raises
  ``ValueError`` — both are programmer errors, not physics.
"""

from __future__ import annotations

import math
import numbers
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from scipy.optimize import minimize_scalar

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.common import conditions_problem, triple_point_problem
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

SUPPORTED_CYCLES = ("two_stage_flash_tank", "two_stage_intercooler")
N_GRID = 25
GEOMETRIC_INDEX = 12  # 0-based: grid has 25 interior points over 26 intervals
_LOG_INSET = 1e-12  # keeps edge brackets strictly inside the open bounds


@dataclass(frozen=True)
class IntermediatePressureOptimum:
    """Result of :func:`optimize_P_int` (numeric fields None unless ok)."""

    topology_id: str
    status: Status
    reason: str | None
    P_int_optimum_Pa: float | None
    cop_optimum: float | None
    cop_geometric_mean: float | None
    relative_gain_vs_geometric_mean: float | None
    n_evaluations: int
    converged: bool
    result: Result | None
    P_evap_Pa: float | None = None
    P_cond_Pa: float | None = None
    at_feasibility_boundary: bool = False


def optimize_P_int(
    cycle_id: str,
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> IntermediatePressureOptimum:
    """Maximise COP over ``P_int_Pa`` for a two-stage cycle (see module docstring)."""
    if cycle_id not in SUPPORTED_CYCLES:
        raise ValueError(
            f"optimize_P_int supports {SUPPORTED_CYCLES}, got cycle_id={cycle_id!r}"
        )
    run = TOPOLOGIES[cycle_id].run
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND

    def _empty(status: Status, reason: str, n_evaluations: int = 0) -> IntermediatePressureOptimum:
        return IntermediatePressureOptimum(
            topology_id=cycle_id,
            status=status,
            reason=reason,
            P_int_optimum_Pa=None,
            cop_optimum=None,
            cop_geometric_mean=None,
            relative_gain_vs_geometric_mean=None,
            n_evaluations=n_evaluations,
            converged=False,
            result=None,
        )

    problem = conditions_problem(conditions)
    if problem is not None:
        return _empty("infeasible", problem)
    domain_problem = triple_point_problem(conditions)
    if domain_problem is not None:
        return _empty("out_of_domain", domain_problem)

    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
    except PropertyDomainError as exc:
        return _empty("out_of_domain", str(exc))
    if not (math.isfinite(p_evap) and math.isfinite(p_cond) and p_cond > p_evap > 0.0):
        return _empty(
            "infeasible",
            f"invalid pressure bounds P_evap={p_evap!r}, P_cond={p_cond!r}",
        )

    cache: dict[float, Result] = {}
    n_evaluations = 0

    def evaluate(p_int: float) -> Result:
        nonlocal n_evaluations
        key = float(p_int)
        if key not in cache:
            n_evaluations += 1
            trial = dict(params)
            trial["P_int_Pa"] = key
            cache[key] = run(conditions, trial)
        return cache[key]

    log_lo, log_hi = math.log(p_evap), math.log(p_cond)
    grid_p = [
        math.exp(log_lo + i * (log_hi - log_lo) / (N_GRID + 1)) for i in range(1, N_GRID + 1)
    ]
    grid_results = [evaluate(p) for p in grid_p]
    # Grid point #13 is the geometric mean sqrt(P_evap*P_cond) by construction.
    geo_result = grid_results[GEOMETRIC_INDEX]
    cop_geo = geo_result.cop if geo_result.status == "ok" else None

    ok_points = [
        (idx, p, res)
        for idx, (p, res) in enumerate(zip(grid_p, grid_results, strict=True))
        if res.status == "ok" and res.cop is not None
    ]
    if len(ok_points) < 3:
        counts = Counter(res.status for res in grid_results)
        return IntermediatePressureOptimum(
            topology_id=cycle_id,
            status="infeasible",
            reason=(
                f"only {len(ok_points)} of {N_GRID} grid points are feasible "
                f"(status counts: {dict(counts)})"
            ),
            P_int_optimum_Pa=None,
            cop_optimum=None,
            cop_geometric_mean=cop_geo,
            relative_gain_vs_geometric_mean=None,
            n_evaluations=n_evaluations,
            converged=False,
            result=None,
            P_evap_Pa=p_evap,
            P_cond_Pa=p_cond,
        )

    best_idx, best_grid_p, best_grid_result = max(ok_points, key=lambda item: item[2].cop)  # type: ignore[arg-type]

    # --- bounded refinement in log(P_int) around the best grid point -------
    def _objective(log_p: float) -> float:
        res = evaluate(math.exp(log_p))
        if res.status != "ok" or res.cop is None:
            return math.inf  # excluded from the optimum, never a fake COP
        return -res.cop

    lo_log = math.log(grid_p[best_idx - 1]) if best_idx > 0 else log_lo + _LOG_INSET
    hi_log = (
        math.log(grid_p[best_idx + 1])
        if best_idx < len(grid_p) - 1
        else log_hi - _LOG_INSET
    )
    converged = False
    scipy_candidate: tuple[float, Result] | None = None
    try:
        opt = minimize_scalar(
            _objective, bounds=(lo_log, hi_log), method="bounded", options={"xatol": 1e-10}
        )
        p_scipy = math.exp(float(opt.x))
        res_scipy = evaluate(p_scipy)
        if res_scipy.status == "ok" and res_scipy.cop is not None:
            scipy_candidate = (p_scipy, res_scipy)
            converged = bool(opt.success)
    except Exception:  # SciPy failure: fall back to the best grid point below.
        converged = False

    # --- candidates: refined point, feasibility boundary (2b), best grid ---
    # Order matters for ties: refined/boundary candidates win exact ties.
    candidates: list[tuple[str, float, Result]] = []
    if scipy_candidate is not None:
        candidates.append(("optimum", scipy_candidate[0], scipy_candidate[1]))
    if cycle_id == "two_stage_intercooler":
        t_int = params.get("T_int_out_K")
        if isinstance(t_int, numbers.Real) and not isinstance(t_int, bool) and math.isfinite(float(t_int)):
            try:
                p_boundary = props.saturation_pressure(float(t_int))
            except PropertyDomainError:
                p_boundary = math.nan
            if math.isfinite(p_boundary) and p_evap < p_boundary < p_cond:
                res_boundary = evaluate(p_boundary)
                if res_boundary.status == "ok" and res_boundary.cop is not None:
                    candidates.append(("boundary", p_boundary, res_boundary))
    candidates.append(("grid", best_grid_p, best_grid_result))

    kind, p_opt, res_opt = max(candidates, key=lambda item: item[2].cop)  # type: ignore[arg-type]
    cop_opt = res_opt.cop
    relative_gain = (
        cop_opt / cop_geo - 1.0
        if (cop_opt is not None and cop_geo is not None and cop_geo != 0.0)
        else None
    )
    return IntermediatePressureOptimum(
        topology_id=cycle_id,
        status="ok",
        reason=None,
        P_int_optimum_Pa=p_opt,
        cop_optimum=cop_opt,
        cop_geometric_mean=cop_geo,
        relative_gain_vs_geometric_mean=relative_gain,
        n_evaluations=n_evaluations,
        converged=converged,
        result=res_opt,
        P_evap_Pa=p_evap,
        P_cond_Pa=p_cond,
        at_feasibility_boundary=(kind == "boundary"),
    )


__all__ = ["IntermediatePressureOptimum", "SUPPORTED_CYCLES", "optimize_P_int"]
