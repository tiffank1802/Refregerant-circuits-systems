"""Step 2c example: COP-optimal intermediate pressure vs the geometric mean.

At 5/45 C, 1 kW cooling, for eta_is = 0.6/0.7/0.8/0.9 (test fixtures, not
literature values — Rule #3): the flash-tank cycle and the intercooler cycle
at T_int_out = 40 C and 60 C (T_sink_K = 308.15). Prints the optimum P_int,
its saturation temperature, P_opt/P_geo, COP at optimum and at the geometric
mean, the gain, stage pressure ratios and discharge temperatures, intercooler
duty (2b), and the +-1 % flatness band from a dense 200-point scan (the
P_int range where COP >= 99 % of the optimum, and its ratio P_hi/P_lo).

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step2c_optimum.py
"""

from __future__ import annotations

import math

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.optimization import optimize_P_int
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
ETAS = (0.6, 0.7, 0.8, 0.9)
T_SINK_K = 308.15


def _flat_band(
    cycle_id: str,
    conditions: Conditions,
    params: dict[str, float],
    cop_optimum: float,
    p_evap: float,
    p_cond: float,
    n: int = 200,
) -> tuple[float, float]:
    """(P_lo, P_hi) of the dense-scan points with COP >= 99 % of the optimum."""
    band: list[float] = []
    for i in range(1, n + 1):
        p_int = math.exp(
            math.log(p_evap) + i * (math.log(p_cond) - math.log(p_evap)) / (n + 1)
        )
        res = TOPOLOGIES[cycle_id].run(conditions, {**params, "P_int_Pa": p_int})
        if res.status == "ok" and res.cop is not None and res.cop >= 0.99 * cop_optimum:
            band.append(p_int)
    return (min(band), max(band)) if band else (math.nan, math.nan)


def _fmt(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def main() -> None:
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    p_geo = math.sqrt(p_evap * p_cond)
    print(
        f"P_evap = {p_evap / 1000:.3f} kPa   P_geo = {p_geo / 1000:.3f} kPa   "
        f"P_cond = {p_cond / 1000:.3f} kPa   Tsat(P_geo) = "
        f"{DEFAULT_BACKEND.saturation_temperature(p_geo) - C_TO_K:.2f} C   "
        f"T_sink = {T_SINK_K - C_TO_K:.0f} C (intercooler rows)"
    )
    header = (
        f"{'eta_is':>6} {'case':<26} {'P_opt[kPa]':>10} {'Tsat_opt[C]':>11} "
        f"{'Popt/Pgeo':>9} {'COPopt':>7} {'COPgeo':>7} {'gain%':>7} {'stagePR':>11} "
        f"{'Td1[C]':>8} {'Td2[C]':>8} {'Q_int[W]':>9} {'1%band[kPa]':>15} {'bandratio':>9} {'bnd':>4}"
    )
    print(header)
    print("-" * len(header))

    cases: list[tuple[str, str, dict[str, float]]] = []
    for eta in ETAS:
        cases.append(("two_stage_flash_tank", "flash tank", {"eta_is": eta}))
        for t_int_c in (40.0, 60.0):
            cases.append((
                "two_stage_intercooler",
                f"intercooler T_int={t_int_c:g} C",
                {
                    "eta_is": eta,
                    "T_int_out_K": t_int_c + C_TO_K,
                    "T_sink_K": T_SINK_K,
                },
            ))

    for cycle_id, label, params in cases:
        opt = optimize_P_int(cycle_id, conditions, params)
        res: Result | None = opt.result
        if opt.status != "ok" or res is None or opt.P_int_optimum_Pa is None:
            print(f"{params['eta_is']:>6.1f} {label:<26} status={opt.status} reason={opt.reason}")
            continue
        p_lo, p_hi = _flat_band(
            cycle_id, conditions, params, opt.cop_optimum or 0.0, p_evap, p_cond  # type: ignore[arg-type]
        )
        stage_pr = "/".join(f"{pr:.2f}" for pr in res.stage_pressure_ratios)
        td = res.stage_discharge_temperatures_K
        gain_pct = (
            opt.relative_gain_vs_geometric_mean * 100.0
            if opt.relative_gain_vs_geometric_mean is not None
            else None
        )
        print(
            f"{params['eta_is']:>6.1f} {label:<26} "
            f"{opt.P_int_optimum_Pa / 1000:>10.3f} "
            f"{DEFAULT_BACKEND.saturation_temperature(opt.P_int_optimum_Pa) - C_TO_K:>11.2f} "
            f"{opt.P_int_optimum_Pa / p_geo:>9.3f} "
            f"{_fmt(opt.cop_optimum, '>7.3f')} {_fmt(opt.cop_geometric_mean, '>7.3f')} "
            f"{_fmt(gain_pct, '>7.2f')} {stage_pr:>11} "
            f"{td[0] - C_TO_K:>8.1f} {td[1] - C_TO_K:>8.1f} "
            f"{_fmt(res.intercooler_duty_W, '>9.1f')} "
            f"{p_lo / 1000:>7.3f}..{p_hi / 1000:<7.3f} {p_hi / p_lo:>9.2f} "
            f"{'BND' if opt.at_feasibility_boundary else '-':>4}"
        )


if __name__ == "__main__":
    main()
