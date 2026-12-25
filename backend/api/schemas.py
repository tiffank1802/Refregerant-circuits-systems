"""Schémas pydantic du contrat v1.0 (voir docs/contract.md).

Pydantic est confiné à ``backend/api/`` ; le cœur physique ne l'importe
jamais. Toutes les quantités sont en unités SI. Chaque modèle de réponse
porte ``contract_version``. Les docstrings des classes alimentent OpenAPI :
elles restent donc en anglais, et la documentation française de chaque
classe est le bloc de commentaires juste au-dessus d'elle.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

CONTRACT_VERSION = "1.1"
_REQUIRED: Any = ...


def unit_field(unit: str, default: Any = _REQUIRED, **kwargs: Any) -> Any:
    """Fabrique un champ pydantic portant son unité dans json_schema_extra.

    Rôle :
        À utiliser dans les modèles pydantic pour déclarer un champ en portant son unité dans json_schema_extra, conformément au contrat v1.0. La fabrique applique le défaut fourni ou l'exigence du champ, sans calculer aucune valeur.

    Entrées (unités) :
        ``unit`` (str, unité du contrat) ; ``default`` (valeur par défaut ou état requis) ; ``**kwargs`` transmis à ``Field``.

    Sorties (unités) :
        Un ``Field`` pydantic avec ``json_schema_extra={"unit": unit}``.

    Équations :
        Aucune : métadonnée d'annotation uniquement.

    Hypothèses :
        Le texte de l'unité est recopié tel quel ; sa validité est testée contre les tables d'unités.

    Limites :
        Ne valide pas la chaîne d'unité ni le défaut fourni.

    Statuts :
        Aucun statut propre : un mauvais appel est une erreur de programmation.

    Références :
        TODO: à compléter après vérification des sources.
    """
    if default is _REQUIRED:
        return Field(json_schema_extra={"unit": unit}, **kwargs)
    return Field(default, json_schema_extra={"unit": unit}, **kwargs)


_f = unit_field


def _number(value: Any) -> Any:
    """Rejette booléens et chaînes là où un nombre JSON est requis."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number")
    return value


# A finite JSON number in requests (no string or boolean coercion, no NaN/Infinity).
FiniteNumber = Annotated[float, BeforeValidator(_number), Field(allow_inf_nan=False)]

class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


# Rôle : Conditions de fonctionnement en SI, côté requête. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class ConditionsIn(_Model):
    """SI operating conditions (contract v1.0)."""

    T_evap_K: FiniteNumber = _f("K")
    T_cond_K: FiniteNumber = _f("K")
    Q_evap_W: FiniteNumber = _f("W")
    T_source_K: FiniteNumber | None = _f("K", None)


# Rôle : Description d'un paramètre de topologie pour l'interface. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class ParameterSpecOut(_Model):
    """One topology parameter as described to the UI."""

    name: str = _f("-")
    label: str = _f("-")
    unit: str = _f("-")
    kind: Literal["float", "int"] = _f("-")
    required: bool = _f("-")
    default: float | None = _f("-", None)
    min: float | None = _f("-", None)
    max: float | None = _f("-", None)
    description: str = _f("-")
    illustrative: bool = _f("-")
    source: str | None = _f("-", None)
    group: Literal["compressor", "ejector", "pump", "heat_exchanger", "cycle", "generator"] = _f("-")
    depends_on: str | None = _f("-", None)
    active_values: list[int | float] | None = _f("-", None)
    choices: list[str] | None = _f("-", None)


# Rôle : Description d'un paramètre indexé (pressions intermédiaires des
#     cascades).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class DynamicParameterSpecOut(_Model):
    pattern: str = _f("-")
    index_from: int = _f("-")
    index_to_expr: str = _f("-")
    unit: str = _f("-")
    description: str = _f("-")
    optional: bool = _f("-", True)


# Rôle : Description complète d'une topologie pour le client. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class TopologySpecOut(_Model):
    contract_version: Literal["1.1"] = _f("-", CONTRACT_VERSION)
    id: str = _f("-")
    label: str = _f("-")
    description: str = _f("-")
    family: Literal["electric", "thermal", "hybrid"] = _f("-")
    parameters: list[ParameterSpecOut] = _f("-")
    dynamic_parameters: list[DynamicParameterSpecOut] = _f("-", [])
    conditions_used: list[str] = _f("-")


# Rôle : Un point d'état sérialisé (SI, null si indisponible). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class StatePointOut(_Model):
    index: int = _f("-")
    role: str = _f("-")
    label: str = _f("-")
    T_K: float | None = _f("K", None)
    P_Pa: float | None = _f("Pa", None)
    h_J_per_kg: float | None = _f("J/kg", None)
    s_J_per_kgK: float | None = _f("J/(kg K)", None)
    rho_kg_per_m3: float | None = _f("kg/m3", None)
    x: float | None = _f("1", None)
    mass_flow_kg_per_s: float | None = _f("kg/s", None)


# Rôle : Flux énergétiques d'un résultat (W), totaux et par étage. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class FlowsOut(_Model):
    """Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
    Q_int_k_W) are additive extras allowed here."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    Q_evap_W: float | None = _f("W", None)
    Q_cond_W: float | None = _f("W", None)
    Q_gen_W: float | None = _f("W", None)
    W_comp_W: float | None = _f("W", None)
    W_pump_W: float | None = _f("W", None)
    Q_int_W: float | None = _f("W", None)


# Rôle : Résultat sérialisé d'un cycle (contrat v1.0). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class ResultOut(_Model):
    contract_version: Literal["1.1"] = _f("-", CONTRACT_VERSION)
    topology_id: str = _f("-")
    status: str = _f("-")
    reason: str | None = _f("-", None)
    warnings: list[str] = _f("-", [])
    cop_basis: str = _f("-")
    COP: float | None = _f("1", None, alias="COP")
    electric_power_W: float | None = _f("W", None)
    thermal_input_W: float | None = _f("W", None)
    mass_flows_kg_per_s: dict[str, float] = _f("kg/s", {})
    state_points: list[StatePointOut] = _f("-", [])
    stage_pressure_ratios: list[float] = _f("1", [])
    stage_discharge_temperatures_K: list[float] = _f("K", [])
    stage_suction_volume_flows_m3_per_s: list[float] = _f("m3/s", [])
    stage_intercooler_duties_W: list[float] = _f("W", [])
    intercooler_duty_W: float | None = _f("W", None)
    suction_volume_flow_m3_per_s: float | None = _f("m3/s", None)
    pressure_ratio: float | None = _f("1", None)
    discharge_temperature_K: float | None = _f("K", None)
    diagnostics: dict[str, float | None] = _f("-", {})
    parameters: dict[str, float | None] = _f("-", {})
    flows: FlowsOut = _f("W", default_factory=FlowsOut)


# Rôle : Critères sérialisés (valeurs, raisons, avertissements). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CriteriaResultOut(_Model):
    contract_version: Literal["1.1"] = _f("-", CONTRACT_VERSION)
    values: dict[str, float | None] = _f("-", {})
    reasons: dict[str, str] = _f("-", {})
    warnings: list[str] = _f("-", [])
    cop_basis: str = _f("-")


# Rôle : Coordonnées logiques d'un nœud dans la grille du canvas. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class PositionOut(_Model):
    x: int = _f("-")
    y: int = _f("-")


NodeType = Literal[
    "evaporator", "condenser", "compressor", "flash_tank", "intercooler",
    "expansion_valve", "ejector", "generator", "pump", "separator", "mixer", "splitter",
    "heat_sink", "heat_source", "power_source", "load",
]


# Rôle : Nœud du graphe de circuit sérialisé. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class NodeOut(_Model):
    id: str = _f("-")
    type: NodeType = _f("-")
    label: str = _f("-")
    stage: int | None = _f("-", None)
    editable_params: list[str] = _f("-", [])
    position: PositionOut = _f("-")


# Rôle : Arête du graphe de circuit sérialisée, avec débit massique résolu.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class EdgeOut(_Model):
    id: str = _f("-")
    source: str = _f("-")
    target: str = _f("-")
    source_port: str = _f("-")
    target_port: str = _f("-")
    kind: Literal["refrigerant", "heat", "work"] = _f("-")
    state_role: str | None = _f("-", None)
    flow_key: str | None = _f("-", None)
    mass_flow_kg_per_s: float | None = _f("kg/s", None)
    label: str = _f("-")


# Rôle : Graphe de circuit d'une topologie aux paramètres donnés. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class GraphOut(_Model):
    contract_version: Literal["1.1"] = _f("-", CONTRACT_VERSION)
    topology_id: str = _f("-")
    params_echo: dict[str, float] = _f("-", {})
    nodes: list[NodeOut] = _f("-")
    edges: list[EdgeOut] = _f("-")


# Rôle : Valeur illustrative emballée (jamais une valeur de littérature).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class IllustrativeValue(_Model):
    """A numeric input that is NOT a literature value (source stays null)."""

    value: float = _f("-")
    illustrative: bool = _f("-", True)
    source: str | None = _f("-", None)


# Rôle : Paramètres de critères d'un preset illustratif. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class PresetCriteriaOut(_Model):
    T0_rule: str = _f("-")
    condenser_pinch_K: IllustrativeValue = _f("K")
    work_coefficient: IllustrativeValue = _f("1")
    tip_speed_m_per_s: IllustrativeValue = _f("m/s")
    primary_energy_per_electric: IllustrativeValue = _f("1")
    primary_energy_per_heat_scenarios: dict[str, IllustrativeValue] = _f("1")


# Rôle : Preset nommé illustratif (critères + efficacités). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; null = valeur absente, jamais NaN.
# Limites :
#     Ne calcule rien ; voir les modules de simulation.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class PresetOut(_Model):
    contract_version: Literal["1.1"] = _f("-", CONTRACT_VERSION)
    id: str = _f("-")
    illustrative: bool = _f("-", True)
    criteria_params: PresetCriteriaOut = _f("-")
    efficiencies: dict[str, IllustrativeValue] = _f("-")


__all__ = [
    "CONTRACT_VERSION",
    "ConditionsIn",
    "CriteriaResultOut",
    "DynamicParameterSpecOut",
    "EdgeOut",
    "FiniteNumber",
    "FlowsOut",
    "GraphOut",
    "IllustrativeValue",
    "NodeOut",
    "ParameterSpecOut",
    "PositionOut",
    "PresetCriteriaOut",
    "PresetOut",
    "ResultOut",
    "StatePointOut",
    "TopologySpecOut",
    "unit_field",
]
