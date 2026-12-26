"""Conditions opératoires (T_evap, T_cond, Q_evap) -> spécifications du modèle.

Une seule fonction backend, ``apply_conditions``, traduit les
conditions en spécifications du modèle JSON (copie profonde : le
modèle d'entrée n'est jamais muté) et retourne le modèle adapté plus
la liste des spécifications « owned » qu'elle écrit. Le modèle adapté
est ensuite la seule source de vérité (canvas, balayage, inspecteur
lisent le même modèle) ; l'UI signale explicitement les specs owned
pour que toute édition manuelle soit vue comme écrasable au prochain
Apply. Aucune valeur n'est calculée hors du backend de propriétés et
de TESPy : le débit imposé dérive des enthalpies de saturation
CoolProp des deux températures, exactement les états que le réseau
résout, donc la chaleur évaporateur résolue égale ``Q_evap_W``.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

from r718_cycles.modeler.validation import _is_number
from r718_cycles.props import PropertyDomainError, backend_for_fluid


class ConditionsError(ValueError):
    """Conditions invalides ou modèle sans adaptateur (jamais un statut de solveur)."""


def _conditions_triplet(conditions: Any) -> tuple[float, float, float]:
    """Lit/valide (T_evap_K, T_cond_K, Q_evap_W) ; ``ConditionsError`` sinon."""
    if not isinstance(conditions, Mapping):
        raise ConditionsError("conditions must be an object {T_evap_K, T_cond_K, Q_evap_W}")
    values: list[float] = []
    for key in ("T_evap_K", "T_cond_K", "Q_evap_W"):
        value = conditions.get(key)
        if not _is_number(value):
            raise ConditionsError(f"condition {key!r} must be a finite number")
        values.append(float(value))
    t_evap, t_cond, q_evap = values
    if q_evap <= 0.0:
        raise ConditionsError(f"Q_evap_W must be positive, got {q_evap!r}")
    if t_cond <= t_evap:
        raise ConditionsError(
            f"T_cond_K must exceed T_evap_K (got T_cond_K={t_cond!r}, T_evap_K={t_evap!r})"
        )
    return t_evap, t_cond, q_evap


def _connection(model: Mapping[str, Any], connection_id: str) -> dict[str, Any]:
    """Connexion du modèle par id, ou ``ConditionsError`` explicite."""
    for connection in model["connections"]:
        if isinstance(connection, Mapping) and connection.get("id") == connection_id:
            return connection  # type: ignore[return-value]
    raise ConditionsError(f"template structure unexpected: missing connection {connection_id!r}")


def _set_spec(connection: dict[str, Any], prop: str, value: Any) -> None:
    """Pose une spécification scalaire/composition sur la copie du modèle."""
    specs = connection.get("specifications")
    if not isinstance(specs, dict):
        specs = {}
        connection["specifications"] = specs
    specs[prop] = value


def _owned(*pairs: tuple[str, str]) -> list[dict[str, str]]:
    """Liste owned sérialisable [{connection, property}]."""
    return [{"connection": conn, "property": prop} for conn, prop in pairs]


def _simple_stage(model: dict[str, Any], t_evap: float, t_cond: float, q_evap: float) -> list[dict[str, str]]:
    """Adapte un modèle simple-stage (mêmes ids que ``cases/simple_stage.json``).

    Spécifications miroir du réseau de référence
    (``cycles_tespy/simple_stage_ref``) : sortie évaporateur en vapeur
    saturée à ``T_evap``, sortie condenseur en liquide saturé à
    ``T_cond``, et débit imposé ``Q_evap / (h_g(T_evap) - h_f(T_cond))``
    (le détendeur est isenthalpique, donc ``h`` en entrée évaporateur
    égale ``h_f(T_cond)``). Les paramètres de composants (``eta_s``…)
    ne sont pas owned : l'inspecteur les édite librement.
    """
    evap_outlet = _connection(model, "evap_outlet")
    cond_outlet = _connection(model, "cond_outlet")
    ev_inlet = _connection(model, "ev_inlet")
    fluid_spec = (evap_outlet.get("specifications") or {}).get("fluid")
    fluid = next(iter(fluid_spec), "water") if isinstance(fluid_spec, Mapping) and fluid_spec else "water"
    try:
        backend = backend_for_fluid(str(fluid))
    except PropertyDomainError as exc:
        raise ConditionsError(f"unknown fluid {fluid!r}: {exc}") from exc
    triple_k = backend.triple_point_temperature()
    if t_evap < triple_k:
        raise ConditionsError(
            f"T_evap_K={t_evap!r} is below the {backend.fluid} triple point "
            f"({triple_k} K); liquid-vapour properties are undefined there"
        )
    try:
        h_evap = backend.h("P", backend.saturation_pressure(t_evap), "Q", 1.0)
        h_cond = backend.h("P", backend.saturation_pressure(t_cond), "Q", 0.0)
    except PropertyDomainError as exc:
        raise ConditionsError(f"property evaluation failed: {exc}") from exc
    dh = h_evap - h_cond
    if not dh > 0.0:  # couvre aussi NaN
        raise ConditionsError(f"evaporator enthalpy rise must be positive, got {dh!r}")
    _set_spec(evap_outlet, "T", t_evap)
    _set_spec(evap_outlet, "x", 1.0)
    _set_spec(evap_outlet, "fluid", {backend.fluid: 1.0})
    _set_spec(cond_outlet, "T", t_cond)
    _set_spec(cond_outlet, "x", 0.0)
    _set_spec(ev_inlet, "m", q_evap / dh)
    return _owned(
        ("evap_outlet", "T"),
        ("evap_outlet", "x"),
        ("evap_outlet", "fluid"),
        ("cond_outlet", "T"),
        ("cond_outlet", "x"),
        ("ev_inlet", "m"),
    )


# Adaptateurs par nom de modèle livré (``model["name"]``) ; simple_stage et
# sa variante à connexion de puissance partagent la même structure fluide.
_CONDITION_ADAPTERS = {
    "simple_stage": _simple_stage,
    "simple_stage_power_connection": _simple_stage,
}


def apply_conditions(model: Any, conditions: Any) -> dict[str, Any]:
    """Traduit les conditions opératoires en spécifications du modèle.

    Rôle : unique point de traduction conditions -> specs ; retourne
    le modèle adapté (copie profonde, entrée jamais mutée) et la liste
    des spécifications owned écrites par l'adaptateur.

    Entrées (unités) : ``model`` JSON (mapping, ``name`` désignant un
    adaptateur enregistré) ; ``conditions`` = ``{T_evap_K (K),
    T_cond_K (K), Q_evap_W (W)}``, tous finis, ``Q_evap_W > 0`` et
    ``T_cond_K > T_evap_K`` (au-dessus du point triple du fluide).

    Sorties (unités) : ``{"model": modèle adapté, "owned": [{connection,
    property}]}`` ; ``ConditionsError`` (422 côté API) sinon, sans
    modèle partiellement adapté.

    Équations : enthalpies de saturation du backend de propriétés
    (CoolProp via ``props.py``) ; le reste est imposé tel quel au
    solveur TESPy — aucun cycle n'est résolu ici.

    Hypothèses : la structure du modèle correspond à l'adaptateur de
    son ``name`` (ids de connexions vérifiés, sinon erreur explicite).

    Limites : un adaptateur par famille de modèles livrés ; les
    paramètres de composants ne sont jamais écrits ici.

    Statuts : ``ConditionsError`` pour toute entrée invalide ; la
    convergence physique reste l'affaire du solveur sur le modèle adapté.

    Références : ``cycles_tespy.simple_stage_ref`` (réseau miroir) ;
    ``r718_cycles.props.backend_for_fluid``.
    """
    if not isinstance(model, Mapping) or not isinstance(model.get("connections"), list):
        raise ConditionsError("model must be an object with a 'connections' list")
    t_evap, t_cond, q_evap = _conditions_triplet(conditions)
    adapter = _CONDITION_ADAPTERS.get(model.get("name"))
    if adapter is None:
        raise ConditionsError(f"no conditions adapter for template {model.get('name')!r}")
    adapted: dict[str, Any] = copy.deepcopy(dict(model))
    owned = adapter(adapted, t_evap, t_cond, q_evap)
    return {"model": adapted, "owned": owned}
