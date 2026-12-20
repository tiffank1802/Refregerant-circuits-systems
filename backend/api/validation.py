"""Validation des paramètres de requête à la frontière HTTP.

Seuls les problèmes de requête sont signalés ici, en ``ApiError`` 4xx :
topologie inconnue, nom de paramètre inconnu, valeur non numérique/non
finie, paramètre entier non entier, valeur hors bornes déclarées, ou
paramètre requis manquant.

Les problèmes physiques ne sont PAS vérifiés ici : par exemple une pression
intermédiaire hors de la plage du cycle, ou une température de sortie
d'échangeur thermodynamiquement impossible, dépendent des conditions ; le
cycle les évalue et les rapporte en statut ``infeasible`` (HTTP 200).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from r718_cycles.cycles import TOPOLOGIES

from api.errors import ApiError
from api.topology import build_topology_spec

# Intermediate-pressure keys accepted by the cascade topologies.
_DYNAMIC_KEY_PATTERN = r"P_int_[1-9][0-9]*_Pa"


def _is_number(value: object) -> bool:
    """True for a real int/float, excluding bool (a subclass of int)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_params(
    topology_id: str,
    params: Mapping[str, float | None],
    max_n_stages: int,
) -> dict[str, float]:
    """Valide les paramètres d'une requête contre la TopologySpec.

Rôle :
    À utiliser à la frontière HTTP, avant toute simulation, pour
    rejeter les paramètres de requête malformés ou hors bornes
    déclarées. Elle ne juge jamais la faisabilité physique, qui
    dépend des conditions et reste du ressort du cycle.
Entrées (unités) :
    ``topology_id`` (str) ; ``params`` (mapping nom -> nombre ou None) ;
    ``max_n_stages`` (entier, garde de ressource). Les entrées None
    sont ignorées ; les clés dynamiques ``P_int_{k}_Pa`` ne sont
    acceptées que pour les cascades.

Sorties (unités) :
    Dict des paramètres convertis en float (unités du contrat),
    dans l'ordre fourni, sans les entrées None.

Équations :
    Bornes inclusives des ParameterSpec ; n_stages entier et <= max_n_stages ;
    clés dynamiques strictement positives (la stricte croissance est
    jugée par le cycle, pas ici).

Hypothèses :
    La spec est construite par ``build_topology_spec`` (source unique).

Limites :
    Ne calcule aucun cycle et ne juge aucune faisabilité physique.

Statuts :
    ``ApiError`` 404 unknown_topology ; 422 unknown_parameter /
    validation_error / out_of_bounds / missing_parameter, avec le champ
    ``params.<nom>`` concerné.

Références :
    TODO: à compléter après vérification des sources.
"""
    if topology_id not in TOPOLOGIES:
        raise ApiError(
            404,
            "unknown_topology",
            f"unknown topology {topology_id!r}",
            field="topology_id",
        )

    spec = build_topology_spec(topology_id)
    static = {parameter.name: parameter for parameter in spec.parameters}
    allows_dynamic = bool(spec.dynamic_parameters)

    def _is_active(parameter: object) -> bool:
        depends_on = getattr(parameter, "depends_on", None)
        active_values = getattr(parameter, "active_values", None)
        if depends_on is None or active_values is None:
            return True
        raw_sel = params.get(depends_on)
        if raw_sel is None:
            sel_spec = static.get(depends_on)
            sel_val = sel_spec.default if sel_spec is not None else None
        elif _is_number(raw_sel) and math.isfinite(raw_sel):
            sel_val = float(raw_sel)
        else:
            return True  # le sélecteur invalide sera rejeté dans la boucle principale
        return sel_val in active_values

    validated: dict[str, float] = {}
    for name, value in params.items():
        if value is None:
            continue
        is_dynamic = (
            allows_dynamic and re.fullmatch(_DYNAMIC_KEY_PATTERN, name) is not None
        )
        parameter = static.get(name)
        if parameter is None and not is_dynamic:
            raise ApiError(
                422,
                "unknown_parameter",
                f"unknown parameter {name!r} for topology {topology_id!r}",
                field=f"params.{name}",
            )
        if not _is_number(value) or not math.isfinite(value):
            raise ApiError(
                422,
                "validation_error",
                f"parameter {name!r} must be a finite number",
                field=f"params.{name}",
            )
        if parameter is not None:
            if parameter.kind == "int" and not float(value).is_integer():
                raise ApiError(
                    422,
                    "validation_error",
                    f"parameter {name!r} must be an integer",
                    field=f"params.{name}",
                )
            if _is_active(parameter):
                if parameter.min is not None and value < parameter.min:
                    raise ApiError(
                        422,
                        "out_of_bounds",
                        f"parameter {name!r} value {value} is below the minimum "
                        f"{parameter.min}",
                        field=f"params.{name}",
                    )
                if parameter.max is not None and value > parameter.max:
                    raise ApiError(
                        422,
                        "out_of_bounds",
                        f"parameter {name!r} value {value} is above the maximum "
                        f"{parameter.max}",
                        field=f"params.{name}",
                    )
        if name == "n_stages" and value > max_n_stages:
            raise ApiError(
                422,
                "out_of_bounds",
                f"n_stages must not exceed {max_n_stages}",
                field="params.n_stages",
            )
        if is_dynamic and value <= 0:
            raise ApiError(
                422,
                "out_of_bounds",
                f"parameter {name!r} must be positive",
                field=f"params.{name}",
            )
        validated[name] = float(value)

    for parameter in spec.parameters:
        if parameter.required and _is_active(parameter) and parameter.name not in validated:
            raise ApiError(
                422,
                "missing_parameter",
                f"missing required parameter {parameter.name!r}",
                field=f"params.{parameter.name}",
            )

    return validated


__all__ = ["validate_params"]
