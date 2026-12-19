"""Step 3c example: ejector-boost hybrid vs simple compression.

At (T_evap, T_cond) = (5, 45) C and (15, 35) C, 1 kW cooling,
eta_is = 0.7, ejector/pump fixtures as in Steps 3a/3b
(eta_nozzle = eta_diffuser = 0.9, eta_mix = 0.95, eta_pump = 0.7),
T_gen = 100/120/140/160 C and P_mid at pressure-ratio exponents
1/3, 1/2, 2/3 between P_evap and P_cond. Prints w, electric COP and gain
vs simple_stage, heat per kW cold, thermal COP, compressor work per kW,
total compressor mass flow per kW cold, compressor specific work,
compressor suction volume flow per kW (and vs simple), compressor inlet
and discharge temperatures, nozzle exit quality/velocity, section areas
per kW (display-normalised from the absolute diagnostics), and warnings.
Print only — no assertion on gains. The headline COP counts electric
power only; heat input is reported separately (see warnings).

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step3c_ejector_boost.py
"""

from __future__ import annotations

import math

from r718_cycles.cycles.ejector_boost import run_ejector_boost
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

ETA_IS = 0.7  # fixture — TODO: verify source
FIXTURES: dict[str, float] = {
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
}
C_TO_K = 273.15


def _num(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def main() -> None:
    print(
        f"eta_is={ETA_IS}, eta_nozzle={FIXTURES['eta_nozzle']}, eta_mix={FIXTURES['eta_mix']}, "
        f"eta_diffuser={FIXTURES['eta_diffuser']}, eta_pump={FIXTURES['eta_pump']} (fixtures)"
    )
    for t_evap_c, t_cond_c in ((5.0, 45.0), (15.0, 35.0)):
        conditions = Conditions.from_celsius(
            t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=1000.0
        )
        simple = run_simple_stage(conditions, {"eta_is": ETA_IS})
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        print(f"--- T_evap={t_evap_c:g} C, T_cond={t_cond_c:g} C, Q_evap=1 kW ---")
        print(
            f"{'case':<34} {'COPel':>6} {'gain%':>7} {'w':>6} {'heat/kW':>8} {'COPth':>6} "
            f"{'Wcomp/kW':>9} {'mcomp[g/s]':>11} {'wspec[kJ/kg]':>13} {'Vcomp[L/s]':>11} "
            f"{'Vratio':>7} {'Tin[C]':>8} {'Tdisch[C]':>10} {'x_noz':>6} {'u_noz[m/s]':>11} "
            f"{'A_thr[cm2]':>11} {'A_mix[cm2]':>11}  warnings"
        )

        def row(label: str, result: Result) -> None:
            if result.status != "ok" or result.cop is None:
                print(f"{label:<34} status={result.status} reason={result.reason}")
                return
            d = result.diagnostics
            gain = (result.cop / (simple.cop or 1.0) - 1.0) * 100.0
            v_ratio = (
                result.suction_volume_flow_m3_per_s / simple.suction_volume_flow_m3_per_s
                if simple.suction_volume_flow_m3_per_s
                else float("nan")
            )
            print(
                f"{label:<34} {result.cop:>6.3f} {gain:>+7.2f} "
                f"{_num(d.get('w_entrainment_ratio'), '>6.3f')} "
                f"{_num(d.get('heat_per_kW_cold'), '>8.3f')} "
                f"{_num(d.get('cop_thermal'), '>6.3f')} "
                f"{_num(d.get('compressor_power_W'), '>9.1f')} "
                f"{_num(result.mass_flows_kg_per_s.get('compressor') * 1000 if 'compressor' in result.mass_flows_kg_per_s else None, '>11.3f')} "
                f"{_num(d['compressor_specific_work_J_per_kg'] / 1000 if 'compressor_specific_work_J_per_kg' in d else None, '>13.1f')} "
                f"{result.suction_volume_flow_m3_per_s * 1000:>11.2f} {v_ratio:>7.3f} "
                f"{_num(d['compressor_inlet_temperature_K'] - C_TO_K if 'compressor_inlet_temperature_K' in d else None, '>8.1f')} "
                f"{result.discharge_temperature_K - C_TO_K:>10.1f} "
                f"{_num(d.get('nozzle_exit_quality'), '>6.3f')} "
                f"{_num(d.get('nozzle_exit_velocity_m_per_s'), '>11.0f')} "
                f"{_num(d['throat_area_m2'] * 1e4 if 'throat_area_m2' in d else None, '>11.3f')} "
                f"{_num(d['mixing_area_m2'] * 1e4 if 'mixing_area_m2' in d else None, '>11.3f')}  "
                f"{'; '.join(result.warnings) if result.warnings else '-'}"
            )

        row("simple_stage", simple)
        for t_gen_c in (100.0, 120.0, 140.0, 160.0):
            for exponent in (1.0 / 3.0, 0.5, 2.0 / 3.0):
                p_mid = p_evap * (p_cond / p_evap) ** exponent
                result = run_ejector_boost(
                    conditions,
                    {
                        **FIXTURES,
                        "eta_is": ETA_IS,
                        "T_gen_K": t_gen_c + C_TO_K,
                        "P_mid_Pa": p_mid,
                    },
                )
                row(f"Tgen={t_gen_c:g}C exp={exponent:.2f}", result)
        print()


if __name__ == "__main__":
    main()
