"""Résultat de sélection -> matrices JSON prêtes à servir (aucune dépendance graphique).

Voir ``docs/maps_schema.md`` pour le schéma v1 (clés, unités, provenance).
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
    """Convertit un résultat de sélection en dictionnaire de matrices JSON.

Rôle :
    À utiliser pour convertir une sélection en matrices JSON servies
    par l'API et affichées par le frontend : les axes sont les
    températures triées, les cellules nulles quand il n'y a pas de
    gagnant. La provenance et les unités accompagnent toujours le
    résultat.
Entrées (unités) :
    ``df_best`` (sortie de ``select_best`` : T_evap_C, T_cond_C, winner,
    parsimonious_winner, value, margin, n_compression_stages,
    free_cooling_possible) ; ``provenance`` optionnel (sinon un défaut
    minimal marqué illustratif) ; ``value_unit`` (str).

Sorties (unités) :
    Dict sérialisable en JSON : axes T_evap_C/T_cond_C triés, matrices
    winner, winner_basis, parsimonious_winner, value, margin,
    n_compression_stages, free_cooling_possible (lignes = T_evap,
    colonnes = T_cond ; None si absent/NaN), plus ``units`` et
    ``provenance``.

Équations :
    Aucune : simple transposition du DataFrame en listes alignées sur axes.

Hypothèses :
    Les points de grille absents donnent des cellules nulles, pas des erreurs.

Limites :
    Ne recalcule ni ne classe : reflète exactement ``df_best``.

Statuts :
    Aucune exception propre pour des entrées bien formées.

Références :
    TODO: à compléter après vérification des sources.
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
