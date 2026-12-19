"""Step 3b example: ejector expansion cycle vs simple vapour compression.

At (T_evap, T_cond) = (5, 45) C and (15, 35) C, 1 kW cooling,
eta_is = 0.7 and ejector fixture efficiencies eta_nozzle = eta_diffuser =
0.9, eta_mix = 0.95 (same fixtures as Step 3a; not literature values).
Prints COP, gain vs simple_stage at the same eta_is, w, P_d/P_evap, lift,
separator quality, compressor suction volume flow per kW, nozzle exit
quality/velocity, section areas per kW, and warnings. Print only — no
assertion on the gain.

Run from ``backend/`` with:  PYTHONPATH=. uv run python examples/step3b_ejector_expansion.py
"""

from __future__ import annotations

from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.types import Conditions, Result

ETA_IS = 0.7  # fixture — TODO: verify source
EJECTOR_PARAMS: dict[str, float] = {
    "eta_is": ETA_IS,
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}
C_TO_K = 273.15


def _fmt(d: dict[str, float], key: str, spec: str) -> str:
    return format(d[key], spec) if key in d else "-"


def _row(label: str, result: Result, cop_simple: float | None) -> None:
    if result.status != "ok" or result.cop is None:
        print(f"{label:<22} status={result.status} reason={result.reason}")
        return
    gain = (result.cop / cop_simple - 1.0) * 100.0 if cop_simple else float("nan")
    d = result.diagnostics
    warnings = "; ".join(result.warnings) if result.warnings else "-"
    print(
        f"{label:<22} COP={result.cop:.3f} gain={gain:+.2f}% "
        f"w={_fmt(d, 'w_entrainment_ratio', '.3f')} "
        f"Pd/Pev={_fmt(d, 'discharge_to_evap_pressure_ratio', '.3f')} "
        f"lift={_fmt(d, 'pressure_lift_Pa', '.1f')}Pa "
        f"x_sep={_fmt(d, 'separator_quality', '.3f')} "
        f"V_suc={result.suction_volume_flow_m3_per_s * 1000:.2f}L/s/kW "
        f"x_noz={_fmt(d, 'nozzle_exit_quality', '.3f')} "
        f"u_noz={_fmt(d, 'nozzle_exit_velocity_m_per_s', '.0f')}m/s "
        f"A_thr={_fmt({k: v * 1e4 for k, v in d.items()}, 'throat_area_m2', '.3f')} "
        f"A_exit={_fmt({k: v * 1e4 for k, v in d.items()}, 'nozzle_exit_area_m2', '.3f')} "
        f"A_mix={_fmt({k: v * 1e4 for k, v in d.items()}, 'mixing_area_m2', '.3f')}cm2/kW {warnings}"
    )


def main() -> None:
    print(
        f"eta_is={ETA_IS}, eta_nozzle={EJECTOR_PARAMS['eta_nozzle']}, "
        f"eta_mix={EJECTOR_PARAMS['eta_mix']}, eta_diffuser={EJECTOR_PARAMS['eta_diffuser']} (fixtures)"
    )
    for t_evap_c, t_cond_c in ((5.0, 45.0), (15.0, 35.0)):
        conditions = Conditions.from_celsius(
            t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=1000.0
        )
        print(f"--- T_evap={t_evap_c:g} C, T_cond={t_cond_c:g} C, Q_evap=1 kW ---")
        simple = run_simple_stage(conditions, {"eta_is": ETA_IS})
        _row("simple_stage", simple, simple.cop)
        ejector = run_ejector_expansion(conditions, EJECTOR_PARAMS)
        _row("ejector_expansion", ejector, simple.cop)
        print()


if __name__ == "__main__":
    main()
