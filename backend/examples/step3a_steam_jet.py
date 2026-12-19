"""Step 3a example: single steam-jet ejector at 5 C evaporation, 1 kW cooling.

Fixture efficiencies (not literature values — Rule #3):
eta_nozzle = eta_diffuser = 0.9, eta_mix = 0.95, eta_pump = 0.7.
Prints, for T_gen = 100/120/140/160 C at condensing temperatures 45 C and
35 C: entrainment ratio w, thermal COP, generator duty, motive mass flow,
nozzle exit quality and velocity, throat and mixing areas per kW, and the
result warnings. Print only — no asserts on COP.

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step3a_steam_jet.py
"""

from __future__ import annotations

from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.types import Conditions

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
}


def main() -> None:
    print(
        "Fixture efficiencies: "
        f"eta_nozzle={PARAMS['eta_nozzle']}, eta_mix={PARAMS['eta_mix']}, "
        f"eta_diffuser={PARAMS['eta_diffuser']}, eta_pump={PARAMS['eta_pump']}"
    )
    for t_cond_c in (45.0, 35.0):
        conditions = Conditions.from_celsius(
            t_evap_c=5.0, t_cond_c=t_cond_c, q_evap_w=1000.0
        )
        print(f"--- T_evap = 5 C, T_cond = {t_cond_c:g} C, Q_evap = 1 kW ---")
        print(
            f"{'T_gen[C]':>9} {'w':>7} {'COP_th':>7} {'Q_gen[kW]':>10} "
            f"{'m_mot[g/s]':>11} {'x_noz':>7} {'u_noz[m/s]':>11} "
            f"{'A_thr[cm2/kW]':>14} {'A_mix[cm2/kW]':>14}  warnings"
        )
        for t_gen_c in (100.0, 120.0, 140.0, 160.0):
            result = run_steam_jet(
                conditions, {**PARAMS, "T_gen_K": t_gen_c + C_TO_K}
            )
            if result.status != "ok":
                print(f"{t_gen_c:>9.0f} status={result.status} reason={result.reason}")
                continue
            d = result.diagnostics
            q_kw = 1.0  # Q_evap = 1 kW by construction
            warnings = "; ".join(result.warnings) if result.warnings else "-"
            print(
                f"{t_gen_c:>9.0f} {d['w_entrainment_ratio']:>7.3f} "
                f"{result.cop:>7.3f} {(result.thermal_input_power_W or 0) / 1000:>10.3f} "
                f"{result.mass_flows_kg_per_s['motive'] * 1000:>11.3f} "
                f"{d.get('nozzle_exit_quality', float('nan')):>7.3f} "
                f"{d['nozzle_exit_velocity_m_per_s']:>11.0f} "
                f"{d['throat_area_m2'] * 1e4 / q_kw:>14.3f} "
                f"{d['mixing_area_m2'] * 1e4 / q_kw:>14.3f}  {warnings}"
            )
        print()


if __name__ == "__main__":
    main()
