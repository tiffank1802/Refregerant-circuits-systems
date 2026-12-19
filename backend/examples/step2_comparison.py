"""Step 2 comparison at 5/45 C, 1 kW cooling, eta_is = 0.7 (test fixture).

Rows: single-stage; two-stage flash tank with P_int = sqrt(P_evap*P_cond);
two-stage intercooler at the same P_int for T_int_out = 28.5/40/60/80 C.
The intercooler rows are run with an illustrative sink temperature equal to
the condensing temperature (T_sink_K = T_cond_K) so the sink warning column
is exercised; the sink affects only the warning, never the physics numbers.
P_int optimisation is Step 2c and is deliberately not done here.

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step2_comparison.py
"""

from __future__ import annotations

import math

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7  # test fixture only — TODO: verify source if adopted as a default
C_TO_K = 273.15


def _fmt(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def main() -> None:
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    p_int = math.sqrt(p_evap * p_cond)
    t_sat_int = DEFAULT_BACKEND.saturation_temperature(p_int)
    print(f"P_evap = {p_evap / 1000:.3f} kPa   P_int = {p_int / 1000:.3f} kPa   "
          f"P_cond = {p_cond / 1000:.3f} kPa   Tsat(P_int) = {t_sat_int - C_TO_K:.2f} C")
    print(f"eta_is = {ETA_FIXTURE} (fixture)   T_sink_K = T_cond_K (illustrative, intercooler rows)")

    cases: list[tuple[str, dict[str, float]]] = [
        ("simple_stage", {"eta_is": ETA_FIXTURE}),
        ("two_stage_flash_tank (P_int=geom)", {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int}),
    ]
    for t_int_c in (28.5, 40.0, 60.0, 80.0):
        cases.append((
            f"two_stage_intercooler (T_int={t_int_c:g} C)",
            {
                "eta_is": ETA_FIXTURE,
                "P_int_Pa": p_int,
                "T_int_out_K": t_int_c + C_TO_K,
                "T_sink_K": conditions.T_cond_K,
            },
        ))

    topology_ids = [
        "simple_stage",
        "two_stage_flash_tank",
        "two_stage_intercooler",
        "two_stage_intercooler",
        "two_stage_intercooler",
        "two_stage_intercooler",
    ]
    results: list[Result] = [
        TOPOLOGIES[tid].run(conditions, params)
        for tid, (_, params) in zip(topology_ids, cases, strict=True)
    ]
    cop_simple = results[0].cop

    header = (
        f"{'case':<42} {'COP':>7} {'gain%':>7} {'W_elec[W]':>10} {'Q_cond[W]':>10} "
        f"{'Q_int[W]':>9} {'m_evap[g/s]':>11} {'m_cond[g/s]':>11} {'V_suc[L/s]':>10} "
        f"{'PR':>6} {'stagePR':>13} {'Td1[C]':>8} {'Td_fin[C]':>10}  warnings"
    )
    print(header)
    print("-" * len(header))
    for (label, _), result in zip(cases, results, strict=True):
        if result.status != "ok" or result.cop is None:
            print(f"{label:<42} status={result.status} reason={result.reason}")
            continue
        gain_pct = (result.cop / cop_simple - 1.0) * 100.0 if cop_simple else float("nan")
        stage_pr = "/".join(f"{pr:.2f}" for pr in result.stage_pressure_ratios)
        td1 = result.stage_discharge_temperatures_K[0] - C_TO_K
        m_cond = result.mass_flows_kg_per_s.get("condenser", result.mass_flow_kg_per_s or 0.0)
        warnings = "; ".join(result.warnings) if result.warnings else "-"
        print(
            f"{label:<42} {result.cop:>7.3f} {gain_pct:>6.1f}% "
            f"{_fmt(result.electric_power_W, '>10.1f')} {_fmt(result.condenser_duty_W, '>10.1f')} "
            f"{_fmt(result.intercooler_duty_W, '>9.1f')} "
            f"{_fmt((result.mass_flow_kg_per_s or 0) * 1000, '>11.3f')} {m_cond * 1000:>11.3f} "
            f"{_fmt((result.suction_volume_flow_m3_per_s or 0) * 1000, '>10.2f')} "
            f"{_fmt(result.pressure_ratio, '>6.2f')} {stage_pr:>13} {td1:>8.1f} "
            f"{_fmt((result.discharge_temperature_K or 0) - C_TO_K, '>10.1f')}  {warnings}"
        )


if __name__ == "__main__":
    main()
