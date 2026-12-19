"""Selection result -> JSON-ready map matrices (no plotting dependency)."""

from __future__ import annotations

import math

import pandas as pd


def _cell(value: object) -> float | None:
    if value is None:
        return None
    number = float(value)  # type: ignore[arg-type]
    return None if math.isnan(number) else number


def to_map(df_best: pd.DataFrame) -> dict[str, object]:
    """Convert a ``select_best`` result into plain-list matrices.

    Axes are the sorted unique temperatures; matrix rows follow the
    T_evap axis, columns the T_cond axis. Missing grid points (or NaN
    values) become ``None`` so the structure is JSON-serialisable as-is.
    """
    t_evap_axis = sorted(float(v) for v in df_best["T_evap_C"].unique())
    t_cond_axis = sorted(float(v) for v in df_best["T_cond_C"].unique())
    lookup: dict[tuple[float, float], object] = {}
    for _, row in df_best.iterrows():
        lookup[(float(row["T_evap_C"]), float(row["T_cond_C"]))] = row

    def matrix(field: str, convert: object) -> list[list[object]]:
        rows: list[list[object]] = []
        for t_evap in t_evap_axis:
            cells: list[object] = []
            for t_cond in t_cond_axis:
                row = lookup.get((t_evap, t_cond))
                cells.append(None if row is None else convert(row.get(field)))  # type: ignore[attr-defined]
            rows.append(cells)
        return rows

    return {
        "T_evap_C": t_evap_axis,
        "T_cond_C": t_cond_axis,
        "winner": matrix("winner", lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else str(v)),
        "winner_basis": matrix("winner_basis", lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else str(v)),
        "value": matrix("value", _cell),
        "margin": matrix("margin", _cell),
        "free_cooling_possible": matrix(
            "free_cooling_possible", lambda v: bool(v) if v is not None else False
        ),
    }


__all__ = ["to_map"]
