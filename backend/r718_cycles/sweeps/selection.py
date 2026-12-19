"""Post-hoc constraints, selection, sensitivity and break-even valuation.

``run_sweep`` itself is constraint-free (computed once); everything here
operates on a finished sweep DataFrame and can be re-applied with
different constraint sets. Compressor-quantity constraints
(``max_tip_mach``, ``max_n_wheels_continuous``,
``max_compressor_suction_volume_...``) are *not applicable* — treated as
satisfied — for cycles with no compressor (``has_compressor`` from
``criteria/stage_map``). A needed criterion that is NaN under an active
constraint is violated as ``"<field>=unknown"``, never satisfied.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import pandas as pd

from r718_cycles.criteria import CriteriaParams
from r718_cycles.criteria.stage_map import TOPOLOGY_STAGE_MAP
from r718_cycles.sweeps.sweep import Constraints

_CONSTRAINT_COLUMNS: dict[str, str] = {
    "max_discharge_temperature_K": "discharge_temperature_K",
    "max_tip_mach": "tip_mach_first_wheel",
    "max_n_wheels_continuous": "n_wheels_continuous",
    "max_compressor_suction_volume_m3_per_s_per_kW": (
        "compressor_suction_volume_flow_m3_per_s_per_kW"
    ),
}
_COMPRESSOR_ONLY_CONSTRAINTS = {
    "max_tip_mach",
    "max_n_wheels_continuous",
    "max_compressor_suction_volume_m3_per_s_per_kW",
}
_EJECTOR_TOPOLOGIES = {"steam_jet_single", "ejector_expansion", "ejector_boost"}
_MINIMIZE_CRITERIA = {
    "n_wheels", "n_wheels_continuous", "discharge_temperature_K",
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "evaporator_vapor_volume_flow_m3_per_s_per_kW", "primary_energy_W",
}
DEFAULT_COMPLEXITY_ORDER: tuple[str, ...] = (
    "has_heat_input", "n_ejectors", "n_compression_stages",
)


def _row_has_compressor(df: pd.DataFrame, idx: object) -> bool:
    if "has_compressor" in df.columns:
        value = df.at[idx, "has_compressor"]
        if isinstance(value, bool):
            return value
    entry = TOPOLOGY_STAGE_MAP.get(str(df.at[idx, "topology"]))
    return entry is not None and entry.kind != "none"


def apply_constraints(df: pd.DataFrame, constraints: Constraints | None = None) -> pd.DataFrame:
    """Return a copy with ``violations`` (list) and ``feasible`` (bool) added."""
    limits = constraints or Constraints()
    out = df.copy()
    violations_col: list[list[str]] = []
    feasible_col: list[bool] = []
    for idx, row in out.iterrows():
        violations: list[str] = []
        for field_name, column in _CONSTRAINT_COLUMNS.items():
            limit = getattr(limits, field_name)
            if limit is None:
                continue
            if field_name in _COMPRESSOR_ONLY_CONSTRAINTS and not _row_has_compressor(out, idx):
                continue  # not applicable without a compressor: satisfied
            value = row[column] if column in out.columns else None
            if value is None or pd.isna(value):
                violations.append(f"{field_name}=unknown")
            elif float(value) > float(limit):
                violations.append(field_name)
        violations_col.append(violations)
        feasible_col.append(bool(row.get("status") == "ok") and not violations)
    out["violations"] = violations_col
    out["feasible"] = feasible_col
    return out


def compute_breakeven(
    df: pd.DataFrame,
    scenarios: Mapping[str, CriteriaParams],
    constraints: Constraints | None = None,
) -> pd.DataFrame:
    """Add per-scenario break-even heat-valuation columns.

    For each thermal/hybrid row and scenario: reference = best electric
    variant at the same grid point (minimum primary energy, alphabetical
    tie-break), computed both under ``constraints`` (the original columns)
    and ignoring constraints (``*_unconstrained`` columns);
    ``pe_heat_breakeven = (PE_ref - P_el*pe_el)/Q_gen`` (negative = never
    wins, even with free heat) and ``wins_with_free_heat = P_el*pe_el <
    PE_ref``. ``electric_feasible_under_constraints`` (per grid point)
    disambiguates NaN break-evens. Unavailable cases are NaN with a
    reason in ``breakeven_reason__<scenario>``.
    """
    out = apply_constraints(df, constraints) if constraints is not None else (
        df.copy() if "feasible" in df.columns else apply_constraints(df, None)
    )
    # Per-grid-point: is any electric variant feasible under the constraints?
    electric_feasible: dict[tuple[object, object], bool] = {}
    for (te, tc), group in out.groupby(["T_evap_C", "T_cond_C"], sort=False):
        electric_feasible[(te, tc)] = bool(
            ((group["cop_basis"] == "electric") & group["feasible"].astype(bool)).any()
        )
    out["electric_feasible_under_constraints"] = [
        electric_feasible[(row["T_evap_C"], row["T_cond_C"])]
        for _, row in out.iterrows()
    ]

    for name, template in scenarios.items():
        pe_el = float(template.primary_energy_per_electric)
        pe_col = f"primary_energy_W__{name}"
        cols = {
            "be": f"pe_heat_breakeven__{name}",
            "wins": f"wins_with_free_heat__{name}",
            "reason": f"breakeven_reason__{name}",
            "be_u": f"pe_heat_breakeven_unconstrained__{name}",
            "wins_u": f"wins_with_free_heat_unconstrained__{name}",
            "reason_u": f"breakeven_unconstrained_reason__{name}",
        }
        be_values: list[float] = [math.nan] * len(out)
        wins_values: list[bool] = [False] * len(out)
        reason_values: list[str] = [""] * len(out)
        be_u_values: list[float] = [math.nan] * len(out)
        wins_u_values: list[bool] = [False] * len(out)
        reason_u_values: list[str] = [""] * len(out)
        positions = {idx: pos for pos, idx in enumerate(out.index)}

        def _reference(group: pd.DataFrame, feasible_only: bool) -> float | None:
            if pe_col not in group.columns:
                return None
            mask = (group["cop_basis"] == "electric") & (group["status"] == "ok") \
                & group[pe_col].notna()
            if feasible_only:
                mask &= group["feasible"].astype(bool)
            electric = group[mask]
            if len(electric) == 0:
                return None
            ordered = electric.sort_values(by=[pe_col, "variant"], ascending=[True, True])
            return float(ordered.iloc[0][pe_col])

        for (_te, _tc), group in out.groupby(["T_evap_C", "T_cond_C"], sort=False):
            ref_constrained = _reference(group, feasible_only=True)
            ref_unconstrained = _reference(group, feasible_only=False)
            for idx, row in group.iterrows():
                if row.get("cop_basis") == "electric":
                    continue
                pos = positions[idx]
                q_gen = row.get("thermal_input_power_W")
                p_el = row.get("electric_power_W")
                for ref, be_arr, wins_arr, reason_arr, suffix in (
                    (ref_constrained, be_values, wins_values, reason_values, ""),
                    (ref_unconstrained, be_u_values, wins_u_values, reason_u_values, " (unconstrained)"),
                ):
                    if row.get("status") != "ok":
                        reason_arr[pos] = f"cycle status is {row.get('status')!r}"
                    elif ref is None:
                        reason_arr[pos] = (
                            "no feasible electric reference at this grid point"
                            if suffix == "" else
                            "no electric reference at this grid point"
                        )
                    elif q_gen is None or pd.isna(q_gen) or float(q_gen) <= 0.0:
                        reason_arr[pos] = "no positive thermal input (Q_gen)"
                    elif p_el is None or pd.isna(p_el):
                        reason_arr[pos] = "no electric power"
                    else:
                        be_arr[pos] = (ref - float(p_el) * pe_el) / float(q_gen)
                        wins_arr[pos] = bool(float(p_el) * pe_el < ref)
        out[cols["be"]] = be_values
        out[cols["wins"]] = wins_values
        out[cols["reason"]] = reason_values
        out[cols["be_u"]] = be_u_values
        out[cols["wins_u"]] = wins_u_values
        out[cols["reason_u"]] = reason_u_values
    return out


def _criterion_column(df: pd.DataFrame, criterion: str, scenario: str | None) -> str:
    if scenario is not None and f"{criterion}__{scenario}" in df.columns:
        return f"{criterion}__{scenario}"
    if criterion in df.columns:
        return criterion
    raise KeyError(f"criterion column not found: {criterion!r} (scenario={scenario!r})")


def _feasible_mask(df: pd.DataFrame, constraints: Constraints | None) -> pd.Series:
    if constraints is not None:
        return apply_constraints(df, constraints)["feasible"].astype(bool)
    if "feasible" in df.columns:
        return df["feasible"].fillna(False).astype(bool)
    return df["status"] == "ok"


def _complexity_value(row: pd.Series, field_name: str) -> float:
    if field_name == "has_heat_input":
        if "thermal_input_power_W" in row and not pd.isna(row["thermal_input_power_W"]):
            return 1.0 if float(row["thermal_input_power_W"]) > 0.0 else 0.0
        return 0.0 if row.get("cop_basis") == "electric" else 1.0
    if field_name == "n_ejectors":
        if "n_ejectors" in row and not pd.isna(row["n_ejectors"]):
            return float(row["n_ejectors"])
        return 1.0 if str(row.get("topology")) in _EJECTOR_TOPOLOGIES else 0.0
    if field_name == "n_compression_stages":
        if "n_compression_stages" in row and not pd.isna(row["n_compression_stages"]):
            return float(row["n_compression_stages"])
        n = row.get("N")
        return float(n) if n is not None and not pd.isna(n) else 0.0
    raise ValueError(f"unknown complexity field: {field_name!r}")


def select_best(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
    restrict_basis: str | Sequence[str] | None = None,
    parsimony_tol: float | None = None,
    complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER,
    maximize: bool | None = None,
) -> pd.DataFrame:
    """Best feasible variant per grid point by ``criterion``.

    Direction: maximise by default; minimise for known cost-like criteria
    (``n_wheels*``, volume flows, discharge temperature, primary energy)
    unless ``maximize`` is given explicitly. Parsimony: among feasible
    candidates within ``parsimony_tol`` (relative) of the best value,
    pick the lexicographically simplest by ``complexity_order`` (fewer =
    simpler; a modelling choice the caller may reorder), then best
    value, then variant name. Ties are deterministic (alphabetical).
    Output: T_evap_C, T_cond_C, winner, winner_basis, value, runner_up,
    runner_up_value, margin (relative), n_feasible,
    free_cooling_possible, parsimonious_winner/basis/value,
    parsimony_applied, n_compression_stages (of the parsimonious pick).
    """
    if parsimony_tol is not None:
        if isinstance(parsimony_tol, bool) or not isinstance(parsimony_tol, (int, float)):
            raise TypeError("parsimony_tol must be a real number or None")
        if not math.isfinite(float(parsimony_tol)) or float(parsimony_tol) < 0.0:
            raise ValueError("parsimony_tol must be finite and >= 0")
    for field_name in complexity_order:
        if field_name not in DEFAULT_COMPLEXITY_ORDER:
            raise ValueError(f"unknown complexity field: {field_name!r}")
    column = _criterion_column(df, criterion, scenario)
    if maximize is None:
        maximize = criterion not in _MINIMIZE_CRITERIA
    feasible = _feasible_mask(df, constraints)
    basis_filter: set[str] | None = None
    if restrict_basis is not None:
        basis_filter = {restrict_basis} if isinstance(restrict_basis, str) else set(restrict_basis)

    def _sort_key(record: dict) -> tuple:
        value_key = -record["value"] if maximize else record["value"]
        return (value_key, record["variant"])

    rows: list[dict[str, object]] = []
    for (t_evap_C, t_cond_C), group in df.groupby(["T_evap_C", "T_cond_C"], sort=True):
        mask = feasible.loc[group.index] & group[column].notna()
        if basis_filter is not None:
            mask &= group["cop_basis"].isin(basis_filter)
        records = [
            {
                "variant": str(row["variant"]),
                "basis": str(row["cop_basis"]),
                "value": float(row[column]),
                "complexity": tuple(_complexity_value(row, f) for f in complexity_order),
                "n_stages": _complexity_value(row, "n_compression_stages"),
            }
            for _, row in group[mask].iterrows()
        ]
        records.sort(key=_sort_key)
        free_cooling = (
            bool(group["free_cooling_possible"].iloc[0])
            if "free_cooling_possible" in group.columns and len(group) > 0 else False
        )
        out_row: dict[str, object] = {
            "T_evap_C": float(t_evap_C), "T_cond_C": float(t_cond_C),
            "winner": None, "winner_basis": None, "value": math.nan,
            "runner_up": None, "runner_up_value": math.nan, "margin": math.nan,
            "n_feasible": len(records), "free_cooling_possible": free_cooling,
            "parsimonious_winner": None, "parsimonious_winner_basis": None,
            "parsimonious_value": math.nan, "parsimony_applied": False,
            "n_compression_stages": math.nan,
        }
        if records:
            best = records[0]
            out_row["winner"] = best["variant"]
            out_row["winner_basis"] = best["basis"]
            out_row["value"] = best["value"]
            if len(records) > 1:
                runner = records[1]
                out_row["runner_up"] = runner["variant"]
                out_row["runner_up_value"] = runner["value"]
                if best["value"] != 0.0:
                    gap = (best["value"] - runner["value"]) if maximize \
                        else (runner["value"] - best["value"])
                    out_row["margin"] = gap / abs(best["value"])
            # Parsimonious pick among candidates within tolerance of the best.
            pick = best
            if parsimony_tol is not None:
                tol_abs = float(parsimony_tol) * abs(best["value"])
                if maximize:
                    eligible = [r for r in records if r["value"] >= best["value"] - tol_abs]
                else:
                    eligible = [r for r in records if r["value"] <= best["value"] + tol_abs]
                pick = min(eligible, key=lambda r: (r["complexity"],) + _sort_key(r))
            out_row["parsimonious_winner"] = pick["variant"]
            out_row["parsimonious_winner_basis"] = pick["basis"]
            out_row["parsimonious_value"] = pick["value"]
            out_row["parsimony_applied"] = bool(pick["variant"] != best["variant"])
            out_row["n_compression_stages"] = pick["n_stages"]
        rows.append(out_row)
    return pd.DataFrame(rows)


def best_per_family(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
    parsimony_tol: float | None = None,
    complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER,
    maximize: bool | None = None,
) -> pd.DataFrame:
    """Best variant per grid point *and* cop_basis family (electric/thermal/hybrid)."""
    parts: list[pd.DataFrame] = []
    for basis in sorted({str(b) for b in df["cop_basis"].dropna().unique()}):
        part = select_best(df, criterion, scenario, constraints, restrict_basis=basis,
                           parsimony_tol=parsimony_tol, complexity_order=complexity_order,
                           maximize=maximize)
        part["cop_basis"] = basis
        parts.append(part)
    if not parts:
        return pd.DataFrame(
            columns=["T_evap_C", "T_cond_C", "winner", "winner_basis", "value",
                     "runner_up", "runner_up_value", "margin", "n_feasible",
                     "free_cooling_possible", "parsimonious_winner",
                     "parsimonious_winner_basis", "parsimonious_value",
                     "parsimony_applied", "n_compression_stages", "cop_basis"]
        )
    return pd.concat(parts, ignore_index=True)


def smallest_feasible_limits(
    df: pd.DataFrame,
    wheel_limits: Sequence[float],
    discharge_limits_K: Sequence[float],
) -> pd.DataFrame:
    """Per grid point: smallest single limits making ≥1 electric variant feasible.

    Wheels and discharge are scanned independently (single-constraint
    sensitivity). A limit works if some electric, ok variant has the
    criterion present and ≤ limit. NaN where no listed limit works.
    """
    wheels_sorted = sorted(float(v) for v in wheel_limits)
    discharge_sorted = sorted(float(v) for v in discharge_limits_K)
    rows: list[dict[str, object]] = []
    for (te, tc), group in df.groupby(["T_evap_C", "T_cond_C"], sort=True):
        electric = group[(group["cop_basis"] == "electric") & (group["status"] == "ok")]

        def _smallest(column: str, limits: list[float]) -> float:
            if column not in electric.columns:
                return math.nan
            values = electric[column].dropna()
            for limit in limits:
                if bool((values <= limit).any()):
                    return limit
            return math.nan

        rows.append({
            "T_evap_C": float(te),
            "T_cond_C": float(tc),
            "smallest_max_n_wheels_continuous": _smallest("n_wheels_continuous", wheels_sorted),
            "smallest_max_discharge_temperature_K": _smallest(
                "discharge_temperature_K", discharge_sorted),
        })
    return pd.DataFrame(rows)


__all__ = [
    "DEFAULT_COMPLEXITY_ORDER",
    "apply_constraints",
    "best_per_family",
    "compute_breakeven",
    "select_best",
    "smallest_feasible_limits",
]
