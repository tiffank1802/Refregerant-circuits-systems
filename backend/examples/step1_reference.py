"""Step 1 reference case printer: 5 C / 45 C, 1 kW cooling.

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step1_reference.py

``eta_is`` values below are caller-supplied test fixtures (0.7 and the
reversible-adiabatic limit 1.0), not literature values — see AGENTS.md Rule #3.
"""

from __future__ import annotations

from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.types import Conditions


def main() -> None:
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    for eta_is in (0.7, 1.0):
        result = run_simple_stage(conditions, {"eta_is": eta_is})
        print(f"--- eta_is = {eta_is}  status = {result.status}  reason = {result.reason}")
        if result.status != "ok":
            continue
        print(
            f"COP = {result.cop:.3f}   W_electric = {result.electric_power_W:.1f} W   "
            f"Q_cond = {result.condenser_duty_W:.1f} W   "
            f"mdot = {result.mass_flow_kg_per_s:.4e} kg/s"
        )
        print(
            f"suction volume flow = {result.suction_volume_flow_m3_per_s:.4e} m^3/s   "
            f"pressure ratio = {result.pressure_ratio:.2f}   "
            f"discharge T = {result.discharge_temperature_K - 273.15:.1f} C"
        )
        print(f"{'pt':>3} {'T [C]':>9} {'P [kPa]':>10} {'h [kJ/kg]':>12} {'s [kJ/kgK]':>11} {'x':>8}")
        for sp in result.state_points:
            x_str = "None" if sp.x is None else f"{sp.x:.4f}"
            print(
                f"{sp.id:>3} {sp.T_K - 273.15:>9.2f} {sp.P_Pa / 1000:>10.3f} "
                f"{sp.h_J_per_kg / 1000:>12.2f} {sp.s_J_per_kgK / 1000:>11.4f} {x_str:>8}"
            )
        print()


if __name__ == "__main__":
    main()
