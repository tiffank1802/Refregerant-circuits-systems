"""Post-hoc constraints, selection and break-even valuation for sweeps.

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
            if value is None or (isinstance(value, float) and math.isnan(value)) or pd.isna(value):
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

    For each thermal/hybrid row and scenario: reference = best feasible
    electric variant at the same grid point (minimum primary energy,
    alphabetical tie-break); ``pe_heat_breakeven = (PE_ref -
    P_el*pe_el)/Q_gen`` (negative = never wins, even with free heat) and
    ``wins_with_free_heat = P_el*pe_el < PE_ref``. Unavailable cases are
    NaN with a reason in ``breakeven_reason__<scenario>``.
    """
    out = apply_constraints(df, constraints) if constraints is not None else (
        df.copy() if "feasible" in df.columns else apply_constraints(df, None)
    )
    for name, template in scenarios.items():
        pe_el = float(template.primary_energy_per_electric)
        pe_col = f"primary_energy_W__{name}"
        be_col = f"pe_heat_breakeven__{name}"
        wins_col = f"wins_with_free_heat__{name}"
        reason_col = f"breakeven_reason__{name}"
        be_values: list[float] = [math.nan] * len(out)
        wins_values: list[bool] = [False] * len(out)
        reason_values: list[str] = [""] * len(out)
        positions = {idx: pos for pos, idx in enumerate(out.index)}
        for (_te, _tc), group in out.groupby(["T_evap_C", "T_cond_C"], sort=False):
            electric = group[
                (group["cop_basis"] == "electric")
                & (group["feasible"].astype(bool))
                & group[pe_col].notna()
            ] if pe_col in group.columns else group.iloc[0:0]
            reference_pe: float | None = None
            if len(electric) > 0:
                electric_sorted = electric.sort_values(
                    by=[pe_col, "variant"], ascending=[True, True]
                )
                reference_pe = float(electric_sorted.iloc[0][pe_col])
            for idx, row in group.iterrows():
                if row.get("cop_basis") == "electric":
                    continue
                pos = positions[idx]
                q_gen = row.get("thermal_input_power_W")
                p_el = row.get("electric_power_W")
                if row.get("status") != "ok":
                    reason_values[pos] = f"cycle status is {row.get('status')!r}"
                elif reference_pe is None:
                    reason_values[pos] = "no feasible electric reference at this grid point"
                elif q_gen is None or pd.isna(q_gen) or float(q_gen) <= 0.0:
                    reason_values[pos] = "no positive thermal input (Q_gen)"
                elif p_el is None or pd.isna(p_el):
                    reason_values[pos] = "no electric power"
                else:
                    be_values[pos] = (reference_pe - float(p_el) * pe_el) / float(q_gen)
                    wins_values[pos] = bool(float(p_el) * pe_el < reference_pe)
        out[be_col] = be_values
        out[wins_col] = wins_values
        out[reason_col] = reason_values
    return out


def _criterion_column(df: pd.DataFrame, criterion: str, scenario: str | None) -> str:
    if scenario is not None and f"{criterion}__{scenario}" in df.columns:
        return f"{criterion}__{str(scenario)}"
    if criterion in df.columns:
        return criterion
    raise KeyError(f"criterion column not found: {criterion!r} (scenario={scenario!r})")


def _feasible_mask(df: pd.DataFrame, constraints: Constraints | None) -> pd.Series:
    if constraints is not None:
        return apply_constraints(df, constraints)["feasible"].astype(bool)
    if "feasible" in df.columns:
        return df["feasible"].fillna(False).astype(bool)
    return df["status"] == "ok"


def select_best(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
    restrict_basis: str | Sequence[str] | None = None,
) -> pd.DataFrame:
    """Best feasible variant per grid point by ``criterion`` (maximise).

    Ties break alphabetically by variant name. Output columns:
    T_evap_C, T_cond_C, winner, winner_basis, value, runner_up,
    runner_up_value, margin (relative), n_feasible, free_cooling_possible.
    """
    column = _criterion_column(df, criterion, scenario)
    feasible = _feasible_mask(df, constraints)
    basis_filter: set[str] | None = None
    if restrict_basis is not None:
        basis_filter = {restrict_basis} if isinstance(restrict_basis, str) else set(restrict_basis)

    rows: list[dict[str, object]] = []
    for (t_evap_C, t_cond_C), group in df.groupby(["T_evap_C", "T_cond_C"], sort=True):
        mask = feasible.loc[group.index] & group[column].notna()
        if basis_filter is not None:
            mask &= group["cop_basis"].isin(basis_filter)
        candidates = group[mask].sort_values(
            by=[column, "variant"], ascending=[False, True]
        )
        free_cooling = (
            bool(group["free_cooling_possible"].iloc[0])
            if "free_cooling_possible" in group.columns and len(group) > 0
            else False
        )
        row: dict[str, object] = {
            "T_evap_C": float(t_evap_C),
            "T_cond_C": float(t_cond_C),
            "winner": None,
            "winner_basis": None,
            "value": math.nan,
            "runner_up": None,
            "runner_up_value": math.nan,
            "margin": math.nan,
            "n_feasible": int(mask.sum()),
            "free_cooling_possible": free_cooling,
        }
        if len(candidates) > 0:
            best = candidates.iloc[0]
            row["winner"] = str(best["variant"])
            row["winner_basis"] = str(best["cop_basis"])
            row["value"] = float(best[column])
            if len(candidates) > 1:
                runner = candidates.iloc[1]
                row["runner_up"] = str(runner["variant"])
                row["runner_up_value"] = float(runner[column])
                if float(best[column]) != 0.0:
                    row["margin"] = (
                        float(best[column]) - float(runner[column])
                    ) / abs(float(best[column]))
        rows.append(row)
    return pd.DataFrame(rows)


def best_per_family(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
) -> pd.DataFrame:
    """Best variant per grid point *and* cop_basis family (electric/thermal/hybrid)."""
    parts: list[pd.DataFrame] = []
    for basis in sorted({str(b) for b in df["cop_basis"].dropna().unique()}):
        part = select_best(df, criterion, scenario, constraints, restrict_basis=basis)
        part["cop_basis"] = basis
        parts.append(part)
    if not parts:
        return pd.DataFrame(
            columns=["T_evap_C", "T_cond_C", "winner", "winner_basis", "value",
                     "runner_up", "runner_up_value", "margin", "n_feasible",
                     "free_cooling_possible", "cop_basis"]
        )
    return pd.concat(parts, ignore_index=True)


__all__ = ["apply_constraints", "best_per_family", "compute_breakeven", "select_best"]
