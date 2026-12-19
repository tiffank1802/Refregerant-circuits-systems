"""Sweep execution: variants x (T_evap, T_cond) grid -> long DataFrame.

This is the only layer (besides example scripts) allowed to import pandas.
``run_sweep`` takes **no constraints** and is computed once; constraints,
selection and break-even are applied post hoc (``sweeps/selection.py``) so
one sweep can serve many constraint sets. Failed points are rows, never
dropped and never exceptions: ``T_cond_K <= T_evap_K + 1 K`` short-circuits
to an infeasible row. Per grid point, ``T0_K = T_cond_K -
condenser_pinch_K`` overrides each scenario template's T0 (documented);
``free_cooling_possible`` (T0 <= T_evap) is an optimistic bound — a real
exchanger needs an approach temperature on top of the pinch.

All scenarios must share the same ``work_coefficient`` and
``tip_speed_m_per_s`` (``ValueError`` otherwise — programmer error), because
the plain (unsuffixed) sizing columns are taken from the first scenario.
"""

from __future__ import annotations

import json
import math
import numbers
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

import pandas as pd

from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.criteria.stage_map import TOPOLOGY_STAGE_MAP, stage_specs_for
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.common import failure_result
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.sweeps.variants import Variant
from r718_cycles.types import Conditions

CELSIUS_OFFSET_K = 273.15
_BASIS_BY_TOPOLOGY = {"steam_jet_single": "thermal", "ejector_boost": "hybrid"}
_EJECTOR_TOPOLOGIES = {"steam_jet_single", "ejector_expansion", "ejector_boost"}


@dataclass(frozen=True)
class Constraints:
    """Optional upper-bound constraints (None = unconstrained)."""

    max_discharge_temperature_K: float | None = None
    max_tip_mach: float | None = None
    max_n_wheels_continuous: float | None = None
    max_compressor_suction_volume_m3_per_s_per_kW: float | None = None

    def __post_init__(self) -> None:
        for name in (
            "max_discharge_temperature_K", "max_tip_mach",
            "max_n_wheels_continuous", "max_compressor_suction_volume_m3_per_s_per_kW",
        ):
            value = getattr(self, name)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, numbers.Real):
                raise TypeError(f"{name} must be a real number or None")
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite")
            if name != "max_discharge_temperature_K" and float(value) <= 0.0:
                raise ValueError(f"{name} must be > 0")


def _has_compressor(topology_id: str) -> bool:
    entry = TOPOLOGY_STAGE_MAP.get(topology_id)
    return entry is not None and entry.kind != "none"


def _finite_float(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must contain real numbers only")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must contain finite values only")
    return result


def run_sweep(
    variants: Sequence[Variant],
    T_evap_K_list: Sequence[float],
    T_cond_K_list: Sequence[float],
    Q_evap_W: float,
    criteria_scenarios: Mapping[str, CriteriaParams],
    condenser_pinch_K: float,
    backend: PropertyBackend | None = None,
) -> pd.DataFrame:
    """Run all variants over the grid; one row per (variant, T_evap, T_cond).

    Returns a long DataFrame with ``df.attrs["elapsed_s"]`` and
    ``df.attrs["n_evaluations"]`` (cycle evaluations actually performed).
    """
    if not criteria_scenarios:
        raise ValueError("criteria_scenarios must not be empty")
    signatures = {
        (p.work_coefficient, p.tip_speed_m_per_s) for p in criteria_scenarios.values()
    }
    if len(signatures) > 1:
        raise ValueError(
            "all criteria scenarios must share work_coefficient and tip_speed_m_per_s"
        )
    pinch = _finite_float("condenser_pinch_K", condenser_pinch_K)
    t_evap_list = [_finite_float("T_evap_K_list", v) for v in T_evap_K_list]
    t_cond_list = [_finite_float("T_cond_K_list", v) for v in T_cond_K_list]
    q_evap = _finite_float("Q_evap_W", Q_evap_W)
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    scenario_names = list(criteria_scenarios)
    first_scenario = scenario_names[0]

    rows: list[dict[str, object]] = []
    n_evaluations = 0
    started = time.perf_counter()
    for variant in variants:
        run = TOPOLOGIES[variant.topology_id].run
        for t_evap_K in t_evap_list:
            for t_cond_K in t_cond_list:
                conditions = Conditions(
                    T_evap_K=t_evap_K, T_cond_K=t_cond_K, Q_evap_W=q_evap
                )
                t0_K = t_cond_K - pinch
                try:
                    params = dict(variant.params_builder(t_evap_K, t_cond_K))
                except PropertyDomainError as exc:
                    params = {}
                    result = failure_result(
                        variant.topology_id, conditions, params, "out_of_domain", str(exc)
                    )
                    result = replace(
                        result, cop_basis=_BASIS_BY_TOPOLOGY.get(
                            variant.topology_id, "electric")
                    )
                else:
                    n_evaluations += 1
                    result = run(conditions, params)
                    if t_cond_K <= t_evap_K + 1.0 and result.status == "ok":
                        failed = failure_result(
                            variant.topology_id, conditions, params, "infeasible",
                            "T_cond_K <= T_evap_K + 1 K: sweep requires a "
                            "condensing temperature more than 1 K above evaporation",
                        )
                        result = replace(failed, cop_basis=result.cop_basis)

                crit_by_scenario = {
                    name: evaluate_criteria(
                        result, conditions,
                        replace(criteria_scenarios[name], T0_K=t0_K),
                        backend=props,
                    )
                    for name in scenario_names
                }
                first_crit = crit_by_scenario[first_scenario]

                # Resolved heat-source temperature (for the T_heat_K column).
                t_heat_K: float | None = None
                if result.thermal_input_power_W not in (None, 0.0):
                    template = criteria_scenarios[first_scenario]
                    raw = template.heat_source_temperature_K
                    if raw is None:
                        raw = result.parameters_used.get("T_gen_K")
                    t_heat_K = float(raw) if isinstance(raw, numbers.Real) else None

                reasons: dict[str, str] = {}
                for key, value in first_crit.values.items():
                    if value is None and key in first_crit.reasons:
                        reasons[key] = first_crit.reasons[key]
                for name in scenario_names:
                    crit = crit_by_scenario[name]
                    for key, value in crit.values.items():
                        if value is None and key in crit.reasons:
                            reasons[f"{key}__{name}"] = crit.reasons[key]

                warnings: list[str] = []
                for w in (*result.warnings, *first_crit.warnings):
                    if w not in warnings:
                        warnings.append(w)

                stage_specs, _map_reason = stage_specs_for(result)
                row: dict[str, object] = {
                    "variant": variant.name,
                    "topology": variant.topology_id,
                    "cop_basis": result.cop_basis,
                    "T_evap_C": t_evap_K - CELSIUS_OFFSET_K,
                    "T_cond_C": t_cond_K - CELSIUS_OFFSET_K,
                    "T_evap_K": t_evap_K,
                    "T_cond_K": t_cond_K,
                    "T0_K": t0_K,
                    "T_gen_C": (variant.t_gen_K - CELSIUS_OFFSET_K
                                if variant.t_gen_K is not None else None),
                    "P_mid_exponent": variant.p_mid_exponent,
                    "N": variant.n_stages,
                    "status": result.status,
                    "reason": result.reason or "",
                    "COP": result.cop,
                    "electric_power_W": result.electric_power_W,
                    "thermal_input_power_W": result.thermal_input_power_W,
                    "has_compressor": _has_compressor(variant.topology_id),
                    "has_heat_input": bool(result.thermal_input_power_W),
                    "n_ejectors": 1 if variant.topology_id in _EJECTOR_TOPOLOGIES else 0,
                    "n_compression_stages": (
                        len(stage_specs) if stage_specs is not None
                        else (variant.n_stages or 0)
                    ),
                    "free_cooling_possible": bool(t0_K <= t_evap_K),
                    "free_cooling_margin_K": t_evap_K - t0_K,
                    "T_heat_K": t_heat_K,
                    "warnings": "; ".join(warnings),
                    "criteria_reasons": json.dumps(reasons, sort_keys=True),
                }
                for key, value in first_crit.values.items():
                    row[key] = value
                for name in scenario_names:
                    for key, value in crit_by_scenario[name].values.items():
                        row[f"{key}__{name}"] = value
                rows.append(row)

    df = pd.DataFrame(rows)
    df.attrs["elapsed_s"] = time.perf_counter() - started
    df.attrs["n_evaluations"] = n_evaluations
    return df


__all__ = ["Constraints", "run_sweep"]
