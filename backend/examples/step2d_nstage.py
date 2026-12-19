"""Step 2d example: N-stage cascades at 5/45 C, 1 kW, eta_is = 0.7 (fixture).

Both cascades for N = 1..5 with default equal pressure ratios (no unequal
split optimisation in this step); intercooler rows use T_int_out = 40 C and
T_sink_K = 308.15. Prints COP, gain vs the same family's N=1, marginal gain
from N-1, max stage pressure ratio, final and max stage discharge
temperatures, and stage-1 suction volume flow. Print only — no asserts on
gains.

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step2d_nstage.py
"""

from __future__ import annotations

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7  # test fixture only — TODO: verify source if adopted as a default
C_TO_K = 273.15


def _row(label: str, result: Result, cop_n1: float, cop_prev: float | None) -> None:
    if result.status != "ok" or result.cop is None:
        print(f"{label:<28} status={result.status} reason={result.reason}")
        return
    gain = (result.cop / cop_n1 - 1.0) * 100.0
    marginal = (result.cop / cop_prev - 1.0) * 100.0 if cop_prev else 0.0
    print(
        f"{label:<28} {result.cop:>7.3f} {gain:>8.2f}% {marginal:>9.2f}% "
        f"{max(result.stage_pressure_ratios):>10.2f} "
        f"{result.discharge_temperature_K - C_TO_K:>12.1f} "
        f"{max(result.stage_discharge_temperatures_K) - C_TO_K:>12.1f} "
        f"{result.stage_suction_volume_flows_m3_per_s[0] * 1000:>14.2f}"
    )


def main() -> None:
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    print(f"eta_is = {ETA_FIXTURE} (fixture)   equal pressure ratios (no split optimisation)")
    print(
        f"{'case':<28} {'COP':>7} {'vs N=1':>9} {'marginal':>10} {'maxPR':>10} "
        f"{'Td_fin[C]':>12} {'Td_max[C]':>12} {'V_suc1[L/s]':>14}"
    )
    print("-" * 104)

    families: list[tuple[str, dict[str, float]]] = [
        ("n_stage_flash_cascade", {}),
        (
            "n_stage_intercooler",
            {"T_int_out_K": 40.0 + C_TO_K, "T_sink_K": 308.15},
        ),
    ]
    short = {"n_stage_flash_cascade": "flash cascade", "n_stage_intercooler": "intercooler cascade"}
    for topology_id, extra in families:
        cop_n1: float | None = None
        cop_prev: float | None = None
        for n in range(1, 6):
            result = TOPOLOGIES[topology_id].run(
                conditions,
                {"eta_is": ETA_FIXTURE, "n_stages": float(n), **extra},
            )
            if cop_n1 is None and result.cop is not None:
                cop_n1 = result.cop
            _row(f"{short[topology_id]} N={n}", result, cop_n1 or 0.0, cop_prev)
            cop_prev = result.cop


if __name__ == "__main__":
    main()
