"""Selection result -> JSON-ready map matrices (no plotting dependency).

See ``docs/maps_schema.md`` for the exported schema, including the
``provenance`` block every exported map carries.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

import pandas as pd


def _cell(value: object) -> float | None:
    if value is None:
        return None
    number = float(value)  # type: ignore[arg-type]
    return None if math.isnan(number) else number


def _winner_cell(value: object) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return str(value)


def to_map(
    df_best: pd.DataFrame,
    provenance: Mapping[str, object] | None = None,
    value_unit: str = "dimensionless",
) -> dict[str, object]:
    """Convert a ``select_best`` result into plain-list matrices.

    Axes are the sorted unique temperatures; matrix rows follow the
    T_evap axis, columns the T_cond axis. Missing grid points (or NaN
    values) become ``None`` so the structure is JSON-serialisable as-is.
    Always includes ``provenance`` (caller-supplied, or a minimal default
    marking the map illustrative) and ``units`` (a unit string per axis
    and per matrix).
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

    def winner_matrix(field: str) -> list[list[object]]:
        if field not in df_best.columns:
            return matrix("winner", _winner_cell)
        return matrix(field, _winner_cell)

    return {
        "T_evap_C": t_evap_axis,
        "T_cond_C": t_cond_axis,
        "winner": matrix("winner", _winner_cell),
        "winner_basis": matrix("winner_basis", _winner_cell),
        "parsimonious_winner": winner_matrix("parsimonious_winner"),
        "value": matrix("value", _cell),
        "margin": matrix("margin", _cell),
        "n_compression_stages": matrix("n_compression_stages", _cell)
        if "n_compression_stages" in df_best.columns else [[None] * len(t_cond_axis) for _ in t_evap_axis],
        "free_cooling_possible": matrix(
            "free_cooling_possible", lambda v: bool(v) if v is not None else False
        ),
        "units": {
            "T_evap_C": "degC",
            "T_cond_C": "degC",
            "winner": "variant name",
            "winner_basis": "cop_basis",
            "parsimonious_winner": "variant name",
            "value": value_unit,
            "margin": "1 (relative)",
            "n_compression_stages": "count",
            "free_cooling_possible": "bool",
        },
        "provenance": dict(provenance) if provenance is not None else {
            "illustrative": True,
            "note": "provenance not supplied by caller",
        },
    }


__all__ = ["to_map"]
