"""Analyse structurelle d'un modèle JSON : degrés de liberté sans résolution.

Le gestionnaire de contraintes du Studio s'appuie sur l'analyse
structurelle native TESPy 0.12.4 (``Network.get_structural_analysis``
et ``Network.get_structure``, décomposition de Dulmage-Mendelsohn du
problème préparé par ``solve(mode="design", init_only=True)`` — aucun
critère de convergence n'est évalué). Chaque partie défectueuse est
rapportée avec ses équations et variables résolues, traduites en
identifiants JSON du modèle (composants/connexions) plutôt qu'en
libellés TESPy.

Sous-contrainte seulement, des spécifications candidates sont
proposées : propriétés numériques du catalogue encore libres sur les
connexions des parties sous-déterminées, chacune vérifiée en
reconstruisant le modèle avec la spécification ajoutée — une
candidate n'est émise que si les degrés de liberté diminuent
effectivement. Les valeurs initiales du solveur (``initial_guesses``,
``val0`` TESPy) ne sont jamais comptées comme contraintes : elles ne
participent ni aux degrés de liberté ni aux suggestions.
"""

from __future__ import annotations

import copy
import math
import warnings
from collections.abc import Mapping
from typing import Any

from r718_cycles.modeler.json_model import (
    BuiltModel,
    _error_entry,
    _snapshot_catalog,
    build_network,
)
from r718_cycles.modeler.validation import validate_model

ANALYSIS_NOTE = (
    "Structural analysis only: a well-posed (green) structure means the "
    "constraints determine every variable — it does not guarantee that "
    "the solver converges."
)

# Valeurs proposées pour une spécification fantôme quand le solveur n'a
# pas déjà une valeur initiale (val0) sur la propriété ; toujours
# modifiables par l'utilisateur avant acceptation.
_DEFAULT_VALUES: dict[str, float] = {
    "x": 1.0,
    "T": 298.15,
    "p": 101325.0,
    "h": 100000.0,
    "s": 1000.0,
    "m": 1.0,
}

# Ordre de préférence des propriétés candidates (fermeture physique
# d'abord : titre et température avant enthalpie/pression).
_PROPERTY_PREFERENCE = ("x", "T", "p", "h", "s", "m")

_MAX_SUGGESTIONS = 3


def _empty(status: str, errors: list[dict[str, Any]]) -> dict[str, Any]:
    """Réponse d'analyse sans contenu structurel (modèle invalide/non construit)."""
    return {
        "status": status,
        "dof": 0,
        "free_variables": [],
        "underdetermined": [],
        "conflicts": [],
        "suggestions": [],
        "errors": errors,
        "note": ANALYSIS_NOTE,
    }


def _prepare(built: BuiltModel) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Prépare le problème sans résoudre et lit l'analyse structurelle TESPy."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # get_structure : FutureWarning d'API instable
        built.network.solve(mode="design", init_only=True)
        parts = built.network.get_structural_analysis()
        structure = built.network.get_structure()
    return parts, structure


def _object_id(label: str, comp_by_label: dict[str, str], conn_by_label: dict[str, str]) -> tuple[str, str]:
    """Identifiant JSON et genre d'un objet TESPy désigné par son libellé."""
    if label in conn_by_label:
        return conn_by_label[label], "connection"
    if label in comp_by_label:
        return comp_by_label[label], "component"
    return label, "unknown"


def _variable_labels(structure: dict[str, Any], comp_by_label: dict[str, str], conn_by_label: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Correspondance étiquette courte TESPy (ex. ``h1``) -> variable du modèle JSON."""
    labels: dict[str, dict[str, Any]] = {}
    for var in structure["variables"]:
        obj_id, kind = _object_id(var["object"], comp_by_label, conn_by_label)
        solver_index = var["solver_index"]
        if isinstance(solver_index, dict):
            for fluid, column in solver_index.items():
                short = f"{fluid}{column}"
                labels[short] = {"id": obj_id, "object_kind": kind, "property": "fluid", "label": short}
        elif solver_index is not None:
            short = f"{var['property']}{solver_index}"
            labels[short] = {"id": obj_id, "object_kind": kind, "property": var["property"], "label": short}
    return labels


def _map_equation(equation: Any, comp_by_label: dict[str, str], conn_by_label: dict[str, str]) -> dict[str, Any]:
    """Traduit une équation TESPy ``(libellé, nom)`` en objet du modèle JSON."""
    label, name = equation[0], equation[1]
    if isinstance(name, (list, tuple)):
        name_str, sub_index = str(name[0]), int(name[1])
    else:
        name_str, sub_index = str(name), None
    obj_id, kind = _object_id(str(label), comp_by_label, conn_by_label)
    return {"id": obj_id, "object_kind": kind, "name": name_str, "sub_index": sub_index}


def _map_parts(parts: list[dict[str, Any]], var_labels: dict[str, dict[str, Any]], comp_by_label: dict[str, str], conn_by_label: dict[str, str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Traduit les parties défectueuses ; rend (sous-déterminées, conflits, DOF)."""
    under: list[dict[str, Any]] = []
    over: list[dict[str, Any]] = []
    dof = 0
    for part in parts:
        variables = [
            var_labels.get(short, {"id": short, "object_kind": "unknown", "property": "", "label": short})
            for short in part["variables"]
        ]
        entry = {
            "equations": [_map_equation(eq, comp_by_label, conn_by_label) for eq in part["equations"]],
            "variables": variables,
        }
        dof += len(part["variables"]) - len(part["equations"])
        (under if part["kind"] == "underdetermined" else over).append(entry)
    return under, over, dof


def _dof_of(parts: list[dict[str, Any]]) -> int:
    """Degrés de liberté d'une analyse brute : somme signée des parties défectueuses."""
    return sum(len(p["variables"]) - len(p["equations"]) for p in parts)


def _initial_value(built: BuiltModel, connection_id: str, prop: str) -> float:
    """Valeur initiale du solveur (val0) si finie, sinon valeur par défaut de la propriété."""
    conn = built.connections.get(connection_id)
    if conn is not None:
        try:
            value = float(conn.get_attr(prop).val0)
        except Exception:  # propriété sans conteneur lisible : repli explicite
            value = math.nan
        if math.isfinite(value):
            return value
    return _DEFAULT_VALUES.get(prop, 1.0)


def _suggestion_pool(model: Mapping[str, Any], catalog: Mapping[str, Any], under: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Candidats (connexion, propriété) libres des parties sous-déterminées, par préférence."""
    ordered: list[str] = []
    for part in under:
        for source in (part["equations"], part["variables"]):
            for item in source:
                if item["object_kind"] == "connection" and item["id"] not in ordered:
                    ordered.append(item["id"])
    connections = {c["id"]: c for c in model.get("connections", []) if isinstance(c, Mapping)}
    pool: list[tuple[str, str]] = []
    for conn_id in ordered:
        spec = connections.get(conn_id)
        if spec is None:
            continue
        entry_kind = "PowerConnection" if spec.get("kind", "fluid") == "power" else "Connection"
        entry = (catalog.get("connections") or {}).get(entry_kind) or {}
        numeric = [k for k, v in (entry.get("specifiable_properties") or {}).items() if v.get("value_kind") == "number"]
        specified = (spec.get("specifications") or {}).keys()
        rank = {name: i for i, name in enumerate(_PROPERTY_PREFERENCE)}
        numeric.sort(key=lambda k: (rank.get(k, len(rank)), k))
        pool.extend((conn_id, prop) for prop in numeric if prop not in specified)
    return pool


def _verify_candidate(model: Mapping[str, Any], connection_id: str, prop: str, value: float) -> int | None:
    """DOF du modèle augmenté de la candidate, ou None si la construction échoue."""
    trial = copy.deepcopy(dict(model))
    trial_connections = trial.get("connections", [])
    for index, spec in enumerate(trial_connections):
        if isinstance(spec, Mapping) and spec.get("id") == connection_id:
            updated = dict(spec)
            specs = dict(spec.get("specifications") or {})
            specs[prop] = value
            updated["specifications"] = specs
            trial_connections[index] = updated
    try:
        parts, _structure = _prepare(build_network(trial))
    except Exception:  # candidate rejetée par TESPy : pas une fermeture valide
        return None
    return _dof_of(parts)


def _suggestions(model: Mapping[str, Any], catalog: Mapping[str, Any], built: BuiltModel, under: list[dict[str, Any]], dof_before: int) -> list[dict[str, Any]]:
    """Spécifications fantômes vérifiées structurellement (chacune réduit les DOF)."""
    if dof_before <= 0 or not under:
        return []
    pool = _suggestion_pool(model, catalog, under)
    budget = 12 if len(model.get("components", [])) <= 24 else 4
    accepted: list[dict[str, Any]] = []
    for conn_id, prop in pool[:budget]:
        value = _initial_value(built, conn_id, prop)
        dof_after = _verify_candidate(model, conn_id, prop, value)
        if dof_after is None or dof_after >= dof_before:
            continue
        accepted.append({
            "connection_id": conn_id,
            "property": prop,
            "value": value,
            "dof_after": dof_after,
            "closes_fully": dof_after == 0,
        })
        if len(accepted) >= _MAX_SUGGESTIONS:
            break
    return accepted


def analyze_model(model: Mapping[str, Any], catalog: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Analyse structurelle d'un modèle JSON sans le résoudre.

Rôle :
    Déterminer, par l'analyse structurelle native TESPy
    (décomposition de Dulmage-Mendelsohn du problème préparé, jamais
    résolu), si le modèle est sous-déterminé, bien posé ou
    sur-déterminé, et rapporter les degrés de liberté, les variables
    libres et les contraintes en conflit, chacune rattachée au
    composant ou à la connexion JSON fautive. Lorsque le modèle est
    sous-déterminé, proposer des spécifications candidates qui
    ferment effectivement le système (vérifiées par reconstruction).

Entrées (unités) :
    ``model`` : mapping JSON du schéma du modélisateur (voir
    ``modeler.json_model``) ; ``catalog`` : catalogue de validation
    (instantané commité par défaut).

Sorties (unités) :
    ``status`` (``under``/``well``/``over``/``invalid``/
    ``build_error``), ``dof`` (degrés de liberté signés, somme des
    parties défectueuses), ``free_variables`` (variables des parties
    sous-déterminées, objets JSON), ``underdetermined`` et
    ``conflicts`` (parties avec équations et variables traduites),
    ``suggestions`` (spécifications fantômes vérifiées, valeurs en
    unités SI), ``errors`` (structurées si ``invalid``/``build_error``)
    et ``note`` rappelant qu'une structure bien posée ne garantit pas
    la convergence du solveur.

Équations :
    Aucune en propre : comptage et décomposition structurelle TESPy
    sur le problème préparé en ``init_only`` (aucune itération).

Hypothèses :
    Le modèle respecte le schéma hors les défauts que la validation
    rapporte ; TESPy 0.12.4 fournit l'analyse structurelle.

Limites :
    L'analyse est structurelle : des équations structurellement
    indépendantes peuvent rester numériquement dégénérées, et un
    modèle bien posé peut ne pas converger. Les valeurs initiales
    (``initial_guesses``) ne sont jamais comptées comme contraintes.
    Le budget de vérification des candidates borne le coût sur les
    grands modèles.

Statuts :
    ``invalid`` si la validation catalogue échoue (aucune
    construction) ; ``build_error`` si la construction ou la
    préparation TESPy échoue ; sinon le statut structurel.

Références :
    ``tespy.networks.Network.get_structural_analysis`` et
    ``get_structure`` (0.12.4) ; ``modeler.json_model.build_network``.
"""
    active_catalog = catalog if catalog is not None else _snapshot_catalog()
    errors = validate_model(model, active_catalog)
    if errors:
        return _empty("invalid", errors)
    try:
        built = build_network(model)
        parts, structure = _prepare(built)
    except Exception as exc:  # construction TESPy : jamais d'analyse inventée
        return _empty("build_error", [_error_entry("build_error", f"{type(exc).__name__}: {exc}")])
    comp_by_label = {label: cid for cid, label in built.labels.items()}
    conn_by_label = {conn.label: cid for cid, conn in built.connections.items()}
    var_labels = _variable_labels(structure, comp_by_label, conn_by_label)
    under, over, dof = _map_parts(parts, var_labels, comp_by_label, conn_by_label)
    status = "over" if over else "under" if under else "well"
    free_variables: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for part in under:
        for var in part["variables"]:
            key = (var["id"], var["object_kind"], var["property"])
            if key not in seen:
                seen.add(key)
                free_variables.append(var)
    return {
        "status": status,
        "dof": dof,
        "free_variables": free_variables,
        "underdetermined": under,
        "conflicts": over,
        "suggestions": _suggestions(model, active_catalog, built, under, dof) if status == "under" else [],
        "errors": [],
        "note": ANALYSIS_NOTE,
    }


__all__ = ["ANALYSIS_NOTE", "analyze_model"]
