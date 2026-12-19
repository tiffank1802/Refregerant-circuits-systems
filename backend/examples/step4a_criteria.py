"""Step 4a example: cross-cycle criteria at 5/45 C and 15/35 C, 1 kW cooling.

eta_is = 0.7 and ejector/pump fixtures as in Steps 3a-3c (not literature
values). CriteriaParams are illustrative required inputs, not sourced:
T0 = 308.15 K, psi = 0.5, u_tip = 350 m/s; scenarios waste heat
(pe_heat = 0) and dedicated boiler (pe_el = 2.5, pe_heat = 1.11).
Rows: simple_stage; flash cascade N=2,3; intercooler cascade N=2
(T_int_out = 40 C, T_sink = 35 C); ejector_expansion; steam jet at
T_gen = 120/160 C; ejector boost at T_gen = 120/160 C (P_mid exponent
2/3). Prints cop_basis, COP, exergy efficiency, Carnot ratio, primary
COP in both scenarios, n_wheels (continuous), tip Mach, evaporator and
compressor suction volume flows per kW, discharge temperature, the
T_heat used, and warnings. Print only — no ranking assertions: COPs of
different bases are never ranked against each other (AGENTS.md Rule 12).

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step4a_criteria.py
"""

from __future__ import annotations

from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.cycles.ejector_boost import run_ejector_boost
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash
from r718_cycles.cycles.n_stage_intercooler import run_n_stage_intercooler
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
ETA_IS = 0.7  # fixture — TODO: verify source
EJECTOR_FIXTURES: dict[str, float] = {
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}
SCENARIOS: dict[str, CriteriaParams] = {
    "waste": CriteriaParams(
        T0_K=308.15, primary_energy_per_electric=2.5,  # fixture — TODO: verify source
        primary_energy_per_heat=0.0, tip_speed_m_per_s=350.0,  # fixture — TODO: verify source
        work_coefficient=0.5,  # fixture — TODO: verify source
    ),
    "boiler": CriteriaParams(
        T0_K=308.15, primary_energy_per_electric=2.5,  # fixture — TODO: verify source
        primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,  # fixture — TODO: verify source
        work_coefficient=0.5,  # fixture — TODO: verify source
    ),
}


def _fmt(value: float | None, spec: str) -> str:
    return "-" if value is None else format(value, spec)


def _row(label: str, result: Result, conditions: Conditions) -> None:
    if result.status != "ok":
        print(f"{label:<34} status={result.status} reason={result.reason}")
        return
    crit_waste = evaluate_criteria(result, conditions, SCENARIOS["waste"])
    crit_boiler = evaluate_criteria(result, conditions, SCENARIOS["boiler"])
    v = crit_boiler.values
    n_wheels = (
        f"{int(v['n_wheels'])} ({v['n_wheels_continuous']:.2f})"
        if v["n_wheels"] is not None
        else "-"
    )
    t_heat_raw = result.parameters_used.get("T_gen_K")
    t_heat_c = (
        f"{float(t_heat_raw) - C_TO_K:.0f}"
        if isinstance(t_heat_raw, (int, float)) and (result.thermal_input_power_W or 0) > 0
        else "-"
    )
    warnings = list(result.warnings)
    for w in crit_waste.warnings:
        if w not in warnings:
            warnings.append(w)
    print(
        f"{label:<34} {result.cop_basis:<8} COP={_fmt(result.cop, '.3f')} "
        f"exeff={_fmt(v['exergy_efficiency'], '.3f')} "
        f"carnot={_fmt(v['carnot_ratio'], '.3f')} "
        f"primCOP(waste/boiler)={_fmt(crit_waste.values['primary_cop'], '.3f')}/"
        f"{_fmt(crit_boiler.values['primary_cop'], '.3f')} "
        f"wheels={n_wheels} tipMach={_fmt(v['tip_mach_first_wheel'], '.3f')} "
        f"Vevap={_fmt(v['evaporator_vapor_volume_flow_m3_per_s_per_kW'], '.4f')} "
        f"Vcomp={_fmt(v['compressor_suction_volume_flow_m3_per_s_per_kW'], '.4f')}m3/s/kW "
        f"Tdisch={_fmt((v['discharge_temperature_K'] or 0) - C_TO_K if v['discharge_temperature_K'] is not None else None, '.1f')}C "
        f"Theat={t_heat_c}C {'; '.join(warnings) if warnings else '-'}"
    )


def main() -> None:
    print("CriteriaParams illustrative fixtures: T0=308.15 K, pe_el=2.5, pe_heat=0 (waste) / 1.11 (boiler), psi=0.5, u_tip=350 m/s")
    for t_evap_c, t_cond_c in ((5.0, 45.0), (15.0, 35.0)):
        conditions = Conditions.from_celsius(
            t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=1000.0
        )
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        p_mid = p_evap * (p_cond / p_evap) ** (2.0 / 3.0)
        print(f"--- T_evap={t_evap_c:g} C, T_cond={t_cond_c:g} C, Q_evap=1 kW ---")
        cases: list[tuple[str, Result]] = [
            ("simple_stage", run_simple_stage(conditions, {"eta_is": ETA_IS})),
            ("flash cascade N=2", run_n_stage_flash(conditions, {"eta_is": ETA_IS, "n_stages": 2.0})),
            ("flash cascade N=3", run_n_stage_flash(conditions, {"eta_is": ETA_IS, "n_stages": 3.0})),
            ("intercooler cascade N=2", run_n_stage_intercooler(conditions, {
                "eta_is": ETA_IS, "n_stages": 2.0,
                "T_int_out_K": 40.0 + C_TO_K, "T_sink_K": 308.15})),
            ("ejector_expansion", run_ejector_expansion(
                conditions, {"eta_is": ETA_IS, **EJECTOR_FIXTURES})),
        ]
        for t_gen_c in (120.0, 160.0):
            cases.append((f"steam_jet Tgen={t_gen_c:g}C", run_steam_jet(conditions, {
                **EJECTOR_FIXTURES, "eta_pump": 0.7, "T_gen_K": t_gen_c + C_TO_K})))
            cases.append((f"ejector_boost Tgen={t_gen_c:g}C exp2/3", run_ejector_boost(conditions, {
                **EJECTOR_FIXTURES, "eta_is": ETA_IS, "eta_pump": 0.7,
                "T_gen_K": t_gen_c + C_TO_K, "P_mid_Pa": p_mid})))
        for label, result in cases:
            _row(label, result, conditions)
        print()


if __name__ == "__main__":
    main()
