"""Modèles de requêtes et réponses HTTP de l'API v1 (voir docs/contract.md).

Les objets de données (Result, Graph, TopologySpec, ...) sont dans
``api/schemas.py`` ; ce module ajoute les enveloppes HTTP autour d'eux.
Chaque champ porte son unité, comme dans ``api/schemas.py``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from api.schemas import (
    CONTRACT_VERSION,
    ConditionsIn,
    CriteriaResultOut,
    FiniteNumber,
    GraphOut,
    PresetOut,
    ResultOut,
    TopologySpecOut,
    unit_field,
)


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


# Rôle : Détail d'erreur de l'enveloppe HTTP (code, message, champ). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class ErrorDetail(_Model):
    code: str = unit_field("-")
    message: str = unit_field("-")
    field: str | None = unit_field("-", None)


# Rôle : Enveloppe d'erreur HTTP renvoyée pour tout échec de requête. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class ErrorResponse(_Model):
    error: ErrorDetail = unit_field("-")


# Rôle : État du service et versions (contrat, paquet, CoolProp, git).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class HealthOut(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    status: Literal["ok"] = unit_field("-", "ok")
    api_version: str = unit_field("-")
    package_version: str = unit_field("-")
    coolprop_version: str = unit_field("-")
    git_commit: str | None = unit_field("-", None)


# Rôle : Liste des TopologySpec enregistrées. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class TopologyListOut(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    topologies: list[TopologySpecOut] = unit_field("-")


# Rôle : Liste des presets illustratifs disponibles. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class PresetListOut(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    presets: list[PresetOut] = unit_field("-")


# Rôle : Requête de graphe : topologie et paramètres (sans simulation).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class GraphRequest(_Model):
    topology_id: str = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})


# Rôle : Paramètres de critères explicites fournis par le client. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CriteriaParamsIn(_Model):
    """Explicit comparison inputs (all required; none has a default)."""

    T0_K: FiniteNumber = unit_field("K")
    primary_energy_per_electric: FiniteNumber = unit_field("1")
    primary_energy_per_heat: FiniteNumber = unit_field("1")
    tip_speed_m_per_s: FiniteNumber = unit_field("m/s")
    work_coefficient: FiniteNumber = unit_field("1")
    heat_source_temperature_K: FiniteNumber | None = unit_field("K", None)


# Rôle : Référence à un preset illustratif et un scénario de chaleur. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class PresetRef(_Model):
    preset_id: str = unit_field("-")
    scenario: str = unit_field("-")


# Rôle : Requête de simulation complète (topologie, conditions, paramètres).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class SimulateRequest(_Model):
    topology_id: str = unit_field("-")
    conditions: ConditionsIn = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})
    criteria_params: CriteriaParamsIn | None = unit_field("-", None)
    preset: PresetRef | None = unit_field("-", None)


# Rôle : Origine des paramètres de critères utilisés (preset ou explicites).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CriteriaProvenanceOut(_Model):
    preset_id: str | None = unit_field("-", None)
    scenario: str | None = unit_field("-", None)
    illustrative: bool | None = unit_field("-", None)
    T0_K: float = unit_field("K")


# Rôle : Réponse de simulation : résultat, critères éventuels, graphe,
#     provenance.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class SimulateResponse(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    result: ResultOut = unit_field("-")
    criteria: CriteriaResultOut | None = unit_field("-", None)
    graph: GraphOut = unit_field("-")
    criteria_provenance: CriteriaProvenanceOut | None = unit_field("-", None)


# Rôle : Un élément de comparaison (topologie et paramètres). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CompareItemIn(_Model):
    label: str | None = unit_field("-", None)
    topology_id: str = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})


# Rôle : Requête de comparaison à conditions partagées (8 éléments au plus).
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CompareRequest(_Model):
    conditions: ConditionsIn = unit_field("-")
    items: list[CompareItemIn] = unit_field("-")
    criteria_params: CriteriaParamsIn | None = unit_field("-", None)
    preset: PresetRef | None = unit_field("-", None)


# Rôle : Résultat d'un élément de comparaison (sans classement). Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CompareItemOut(_Model):
    label: str = unit_field("-")
    topology_id: str = unit_field("-")
    result: ResultOut = unit_field("-")
    criteria: CriteriaResultOut | None = unit_field("-", None)


# Rôle : Comparaison complète, éléments dans l'ordre demandé. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class CompareResponse(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    items: list[CompareItemOut] = unit_field("-")
    criteria_provenance: CriteriaProvenanceOut | None = unit_field("-", None)


# Rôle : Courbe de saturation de l'eau entre point triple et critique.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class SaturationOut(_Model):
    """Saturation curve of water between the triple and the critical point."""

    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    T_triple_K: float = unit_field("K")
    T_critical_K: float = unit_field("K")
    T_K: list[float] = unit_field("K")
    P_Pa: list[float] = unit_field("Pa")
    hf_J_per_kg: list[float] = unit_field("J/kg")
    hg_J_per_kg: list[float] = unit_field("J/kg")
    sf_J_per_kgK: list[float] = unit_field("J/(kg K)")
    sg_J_per_kgK: list[float] = unit_field("J/(kg K)")
    vf_m3_per_kg: list[float] = unit_field("m3/kg")
    vg_m3_per_kg: list[float] = unit_field("m3/kg")


# Rôle : Entrée d'index des cartes précalculées. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class MapEntryOut(_Model):
    name: str = unit_field("-")
    criterion: str | None = unit_field("-", None)
    scenario: str | None = unit_field("-", None)
    constraint_set: str | None = unit_field("-", None)
    parsimonious: bool = unit_field("-", False)
    illustrative: bool | None = unit_field("-", None)


# Rôle : Index des cartes disponibles et présence du dossier. Ce modèle décrit la forme des données du contrat v1.0, sans aucun calcul.
# Entrées (unités) :
#     Champs du modèle (unités selon les champs, en métadonnées unit).
# Sorties (unités) :
#     Objet JSON du contrat v1.0 (mêmes champs).
# Équations :
#     Aucune : forme des données du contrat.
# Hypothèses :
#     Unités SI ; les nombres de requête refusent chaînes, booléens et non-
#     finis.
# Limites :
#     Ne calcule rien ; voir les routes et le service.
# Statuts :
#     Validation pydantic à la frontière HTTP (422) ; les statuts physiques
#     restent dans Result.
# Références :
#     TODO: à compléter après vérification des sources
class MapIndexOut(_Model):
    contract_version: Literal["1.1"] = unit_field("-", CONTRACT_VERSION)
    maps_dir_exists: bool = unit_field("-")
    maps: list[MapEntryOut] = unit_field("-", [])


__all__ = [
    "CompareItemIn",
    "CompareItemOut",
    "CompareRequest",
    "CompareResponse",
    "CriteriaParamsIn",
    "CriteriaProvenanceOut",
    "ErrorDetail",
    "ErrorResponse",
    "GraphRequest",
    "HealthOut",
    "MapEntryOut",
    "MapIndexOut",
    "PresetListOut",
    "PresetRef",
    "SaturationOut",
    "SimulateRequest",
    "SimulateResponse",
    "TopologyListOut",
]
