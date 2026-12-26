"""Conditions opératoires -> spécifications du modèle, déclarées par template.

Chaque template livré déclare ses conditions comme des données
(champs SI + unité d'affichage + conversion affine, règles
d'écriture des spécifications, gardes de domaine, paramètres du
cycle) et un unique interpréteur, ``apply_conditions``, les applique :
copie profonde du modèle (entrée jamais mutée), retour du modèle
adapté et des spécifications « owned » écrites. Le modèle adapté est
ensuite la seule source de vérité (canvas, balayage, inspecteur
lisent le même modèle). Règles : copie d'une condition, constante,
composition du fluide, débit imposé ``Q / (h_chaud - h_froid)`` sur
enthalpies de saturation du backend de propriétés, et sortie
d'échangeur à bande de saturation (vapeur saturée dans la tolérance
maison autour de ``Tsat(P_int)``, température sinon — même traitement
que ``cycles_tespy/intercooler_common``). Aucun cycle n'est résolu ici.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

from r718_cycles.modeler.validation import _is_number
from r718_cycles.props import PropertyDomainError, backend_for_fluid


class ConditionsError(ValueError):
    """Conditions invalides ou modèle sans adaptateur (jamais un statut de solveur)."""


def _field(key: str, label: str, unit: str, factor: float, offset: float,
           default_si: float, kind: str) -> dict[str, Any]:
    """Champ de condition déclaré (conversion affichage : SI = affichage*facteur + offset)."""
    return {"key": key, "label": label, "unit": unit, "factor": factor,
            "offset": offset, "default_si": default_si, "kind": kind}


# Déclarations par template (``model["name"]``). Règles : ``from`` copie
# une condition, ``value`` pose une constante, ``fluid`` pose la
# composition, ``duty``/``hot``/``cold`` imposent un débit
# Q/(h_hot - h_cold) sur saturations, ``kind="band"`` la sortie
# d'échangeur à bande de saturation. Gardes : ``increasing`` (a < b),
# ``pressure_between`` (strictement entre les saturations des deux
# températures), ``at_least_saturation`` (T >= Tsat(P) - tol).
_ADAPTERS: dict[str, dict[str, Any]] = {
    "simple_stage": {
        "fields": [
            _field("T_evap_K", "T_evap", "°C", 1.0, 273.15, 283.15, "temperature"),
            _field("T_cond_K", "T_cond", "°C", 1.0, 273.15, 318.15, "temperature"),
            _field("Q_evap_W", "Q_evap", "kW", 1000.0, 0.0, 1e6, "duty"),
        ],
        "rules": [
            {"connection": "evap_outlet", "property": "T", "from": "T_evap_K"},
            {"connection": "evap_outlet", "property": "x", "value": 1.0},
            {"connection": "evap_outlet", "property": "fluid", "fluid": True},
            {"connection": "cond_outlet", "property": "T", "from": "T_cond_K"},
            {"connection": "cond_outlet", "property": "x", "value": 0.0},
            {"connection": "ev_inlet", "property": "m", "duty": "Q_evap_W",
             "hot": {"sat": "vapour", "T": "T_evap_K"},
             "cold": {"sat": "liquid", "T": "T_cond_K"}},
        ],
        "guards": [{"kind": "increasing", "fields": ["T_evap_K", "T_cond_K"]}],
        "parameters": [{"name": "eta_is", "default": 0.7}],
    },
    "two_stage_flash_tank": {
        # Défauts mesurés (eau, CoolProp) : P_int géométrique entre les
        # saturations de 10 °C et 45 °C.
        "fields": [
            _field("T_evap_K", "T_evap", "°C", 1.0, 273.15, 283.15, "temperature"),
            _field("T_cond_K", "T_cond", "°C", 1.0, 273.15, 318.15, "temperature"),
            _field("P_int_Pa", "P_int", "kPa", 1000.0, 0.0, 3432.8657591577285, "pressure"),
            _field("Q_evap_W", "Q_evap", "kW", 1000.0, 0.0, 1e6, "duty"),
        ],
        "rules": [
            {"connection": "evap_outlet", "property": "T", "from": "T_evap_K"},
            {"connection": "evap_outlet", "property": "x", "value": 1.0},
            {"connection": "evap_outlet", "property": "fluid", "fluid": True},
            {"connection": "cond_outlet", "property": "T", "from": "T_cond_K"},
            {"connection": "cond_outlet", "property": "x", "value": 0.0},
            {"connection": "comp1_discharge", "property": "p", "from": "P_int_Pa"},
            {"connection": "ev_inlet", "property": "m", "duty": "Q_evap_W",
             "hot": {"sat": "vapour", "T": "T_evap_K"},
             "cold": {"sat": "liquid", "P": "P_int_Pa"}},
        ],
        "guards": [
            {"kind": "increasing", "fields": ["T_evap_K", "T_cond_K"]},
            {"kind": "pressure_between", "value": "P_int_Pa",
             "low_T": "T_evap_K", "high_T": "T_cond_K"},
        ],
        "parameters": [{"name": "eta_is", "default": 0.7}],
    },
    "two_stage_intercooler": {
        # Tolérance maison SATURATION_TOL_K = 1e-6 (cycles/two_stage_intercooler.py) ;
        # défaut T_int_out = Tsat(P_int géométrique), dans la bande (x=1).
        "fields": [
            _field("T_evap_K", "T_evap", "°C", 1.0, 273.15, 283.15, "temperature"),
            _field("T_cond_K", "T_cond", "°C", 1.0, 273.15, 318.15, "temperature"),
            _field("P_int_Pa", "P_int", "kPa", 1000.0, 0.0, 3432.8657591577285, "pressure"),
            _field("T_int_out_K", "T_int_out", "°C", 1.0, 273.15, 299.49353111160417, "temperature"),
            _field("Q_evap_W", "Q_evap", "kW", 1000.0, 0.0, 1e6, "duty"),
        ],
        "rules": [
            {"connection": "evap_outlet", "property": "T", "from": "T_evap_K"},
            {"connection": "evap_outlet", "property": "x", "value": 1.0},
            {"connection": "evap_outlet", "property": "fluid", "fluid": True},
            {"connection": "cond_outlet", "property": "T", "from": "T_cond_K"},
            {"connection": "cond_outlet", "property": "x", "value": 0.0},
            {"connection": "comp1_discharge", "property": "p", "from": "P_int_Pa"},
            {"connection": "intercooler_outlet", "kind": "band",
             "T": "T_int_out_K", "P": "P_int_Pa", "tol_K": 1e-6},
            {"connection": "ev_inlet", "property": "m", "duty": "Q_evap_W",
             "hot": {"sat": "vapour", "T": "T_evap_K"},
             "cold": {"sat": "liquid", "T": "T_cond_K"}},
        ],
        "guards": [
            {"kind": "increasing", "fields": ["T_evap_K", "T_cond_K"]},
            {"kind": "pressure_between", "value": "P_int_Pa",
             "low_T": "T_evap_K", "high_T": "T_cond_K"},
            {"kind": "at_least_saturation", "T": "T_int_out_K", "P": "P_int_Pa", "tol_K": 1e-6},
        ],
        "parameters": [{"name": "eta_is", "default": 0.7}],
    },
}
_ADAPTERS["simple_stage_power_connection"] = _ADAPTERS["simple_stage"]


def supported_templates() -> list[str]:
    """Noms de templates dotés d'une déclaration de conditions."""
    return sorted(_ADAPTERS)


def template_declaration(name: Any) -> dict[str, Any] | None:
    """Déclaration sérialisable d'un template (champs, owned, paramètres), ou None."""
    spec = _ADAPTERS.get(name) if isinstance(name, str) else None
    if spec is None:
        return None
    return {
        "fields": [dict(field) for field in spec["fields"]],
        "owned": owned_specs(name),
        "parameters": [dict(param) for param in spec["parameters"]],
    }


def declarations() -> dict[str, Any]:
    """Toutes les déclarations de conditions (endpoint ``GET /model/conditions``)."""
    return {name: template_declaration(name) for name in supported_templates()}


def owned_specs(name: Any) -> list[dict[str, str]]:
    """Spécifications owned d'un template, dérivées de ses règles (ordre des règles)."""
    spec = _ADAPTERS.get(name) if isinstance(name, str) else None
    if spec is None:
        return []
    owned: list[dict[str, str]] = []
    for rule in spec["rules"]:
        if rule.get("kind") == "band":
            owned.append({"connection": rule["connection"], "property": "T"})
            owned.append({"connection": rule["connection"], "property": "x"})
        else:
            owned.append({"connection": rule["connection"], "property": rule["property"]})
    return owned


def _check_values(spec: Mapping[str, Any], conditions: Any) -> dict[str, float]:
    """Valide les valeurs brutes des champs déclarés (finitude, duty > 0)."""
    if not isinstance(conditions, Mapping):
        raise ConditionsError("conditions must be an object of declared condition fields")
    values: dict[str, float] = {}
    for field in spec["fields"]:
        value = conditions.get(field["key"])
        if not _is_number(value):
            raise ConditionsError(f"condition {field['key']!r} must be a finite number")
        values[field["key"]] = float(value)
        if field["kind"] == "duty" and not values[field["key"]] > 0.0:
            raise ConditionsError(f"{field['key']} must be positive, got {value!r}")
    return values


def _backend_for(model: Mapping[str, Any], spec: Mapping[str, Any]) -> Any:
    """Backend du fluide du modèle (spec fluid existante, défaut water) + point triple."""
    fluid: Any = "water"
    connections = [c for c in model["connections"] if isinstance(c, Mapping)]
    for rule in spec["rules"]:
        if rule.get("fluid"):
            # Connexion-règle d'abord, puis les autres : une seule spec
            # fluide du modèle suffit à primer sur le défaut.
            connections.sort(key=lambda c: c.get("id") != rule["connection"])
            break
    for connection in connections:
        existing = (connection.get("specifications") or {}).get("fluid")
        if isinstance(existing, Mapping) and existing:
            fluid = next(iter(existing))
            break
    try:
        return backend_for_fluid(str(fluid))
    except PropertyDomainError as exc:
        raise ConditionsError(f"unknown fluid {fluid!r}: {exc}") from exc


def _check_guards(spec: Mapping[str, Any], values: Mapping[str, float], backend: Any) -> None:
    """Gardes de domaine déclarées : ordres, pressions entre saturations, bandes."""
    triple_k = backend.triple_point_temperature()
    for field in spec["fields"]:
        if field["kind"] == "temperature" and values[field["key"]] < triple_k:
            raise ConditionsError(
                f"{field['key']}={values[field['key']]!r} is below the {backend.fluid} "
                f"triple point ({triple_k} K); liquid-vapour properties are undefined there"
            )
    for guard in spec["guards"]:
        kind = guard["kind"]
        if kind == "increasing":
            low, high = guard["fields"]
            if not values[high] > values[low]:
                raise ConditionsError(
                    f"{high} must exceed {low} (got {high}={values[high]!r}, {low}={values[low]!r})"
                )
        elif kind == "pressure_between":
            p_low = backend.saturation_pressure(values[guard["low_T"]])
            p_high = backend.saturation_pressure(values[guard["high_T"]])
            value = values[guard["value"]]
            if not p_low < value < p_high:
                raise ConditionsError(
                    f"{guard['value']} must lie strictly between the saturation pressures "
                    f"of {guard['low_T']} ({p_low!r} Pa) and {guard['high_T']} ({p_high!r} Pa), "
                    f"got {value!r}"
                )
        elif kind == "at_least_saturation":
            t_sat = backend.saturation_temperature(values[guard["P"]])
            if values[guard["T"]] < t_sat - float(guard["tol_K"]):
                raise ConditionsError(
                    f"{guard['T']} must be >= Tsat({guard['P']}) (compressor suction would "
                    f"be liquid otherwise; got {guard['T']}={values[guard['T']]!r}, "
                    f"Tsat={t_sat!r} K)"
                )


def _connection(model: Mapping[str, Any], connection_id: str) -> dict[str, Any]:
    """Connexion du modèle par id, ou ``ConditionsError`` explicite."""
    for connection in model["connections"]:
        if isinstance(connection, Mapping) and connection.get("id") == connection_id:
            return connection  # type: ignore[return-value]
    raise ConditionsError(f"template structure unexpected: missing connection {connection_id!r}")


def _set_spec(connection: dict[str, Any], prop: str, value: Any) -> None:
    """Pose une spécification sur la copie du modèle."""
    specs = connection.get("specifications")
    if not isinstance(specs, dict):
        specs = {}
        connection["specifications"] = specs
    specs[prop] = value


def _saturation_h(backend: Any, endpoint: Mapping[str, Any], values: Mapping[str, float]) -> float:
    """Enthalpie de saturation (vapour/liquid) d'un bout de règle débit."""
    quality = {"vapour": 1.0, "liquid": 0.0}[str(endpoint["sat"])]
    if "P" in endpoint:
        pressure = values[str(endpoint["P"])]
    else:
        pressure = backend.saturation_pressure(values[str(endpoint["T"])])
    return float(backend.h("P", pressure, "Q", quality))


def _apply_rule(
    model: dict[str, Any], rule: Mapping[str, Any], values: Mapping[str, float], backend: Any
) -> None:
    """Exécute une règle déclarée sur la copie du modèle."""
    connection = _connection(model, str(rule["connection"]))
    if rule.get("kind") == "band":
        t_sat = backend.saturation_temperature(values[str(rule["P"])])
        if abs(values[str(rule["T"])] - t_sat) <= float(rule["tol_K"]):
            _set_spec(connection, "x", 1.0)
            (connection.get("specifications") or {}).pop("T", None)
        else:
            _set_spec(connection, "T", values[str(rule["T"])])
            (connection.get("specifications") or {}).pop("x", None)
        return
    if rule.get("fluid"):
        _set_spec(connection, "fluid", {backend.fluid: 1.0})
    elif "value" in rule:
        _set_spec(connection, str(rule["property"]), rule["value"])
    elif "from" in rule:
        _set_spec(connection, str(rule["property"]), values[str(rule["from"])])
    elif "duty" in rule:
        try:
            dh = _saturation_h(backend, rule["hot"], values) - _saturation_h(
                backend, rule["cold"], values
            )
        except PropertyDomainError as exc:
            raise ConditionsError(f"property evaluation failed: {exc}") from exc
        if not dh > 0.0:  # couvre aussi NaN
            raise ConditionsError(f"evaporator enthalpy rise must be positive, got {dh!r}")
        _set_spec(connection, str(rule["property"]), values[str(rule["duty"])] / dh)


def apply_conditions(model: Any, conditions: Any) -> dict[str, Any]:
    """Traduit les conditions opératoires en spécifications du modèle.

    Rôle : unique point de traduction conditions -> specs ; interprète
    la déclaration du template (règles + gardes) sur une copie
    profonde — l'entrée n'est jamais mutée — et retourne le modèle
    adapté plus les spécifications owned écrites.

    Entrées (unités) : ``model`` JSON (mapping, ``name`` désignant un
    template déclaré) ; ``conditions`` = champs déclarés du template
    en unités SI (``{T_evap_K, T_cond_K, Q_evap_W}`` pour
    simple_stage), finis, gardes du template satisfaites.

    Sorties (unités) : ``{"model": modèle adapté, "owned": [{connection,
    property}]}`` ; ``ConditionsError`` (422 côté API) sinon, sans
    modèle partiellement adapté.

    Équations : enthalpies de saturation du backend de propriétés
    (CoolProp via ``props.py``) pour les débits imposés ; le reste est
    imposé tel quel au solveur TESPy — aucun cycle n'est résolu ici.

    Hypothèses : la structure du modèle correspond à la déclaration
    de son ``name`` (ids de connexions vérifiés, sinon erreur explicite).

    Limites : un interpréteur partagé, des déclarations par template ;
    les paramètres de composants ne sont jamais écrits ici.

    Statuts : ``ConditionsError`` pour toute entrée invalide ; la
    convergence physique reste l'affaire du solveur sur le modèle adapté.

    Références : ``cycles_tespy/*_ref.py`` (réseaux miroirs) ;
    ``r718_cycles.props.backend_for_fluid``.
    """
    if not isinstance(model, Mapping) or not isinstance(model.get("connections"), list):
        raise ConditionsError("model must be an object with a 'connections' list")
    name = model.get("name")
    spec = _ADAPTERS.get(name) if isinstance(name, str) else None
    if spec is None:
        raise ConditionsError(f"no conditions adapter for template {name!r}")
    values = _check_values(spec, conditions)
    backend = _backend_for(model, spec)
    _check_guards(spec, values, backend)
    adapted: dict[str, Any] = copy.deepcopy(dict(model))
    for rule in spec["rules"]:
        _apply_rule(adapted, rule, values, backend)
    return {"model": adapted, "owned": owned_specs(name)}
