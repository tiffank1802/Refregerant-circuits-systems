"""Étude paramétrique d'un modèle JSON du Studio : une entrée variée.

Une seule entrée est variée — un paramètre de composant déjà imposé,
une spécification scalaire de connexion déjà présente (le fluide,
objet imbriqué, est exclu), ou une condition opératoire déclarée du
template (l'adaptateur de conditions unique réécrit alors les specs
owned à chaque point ; varier directement une spec owned est rejeté
au profit de la condition) — sur une liste de
valeurs bornée. Chaque point résout une copie profonde du modèle
(``solve_json_model``) : le modèle de base n'est jamais muté et les
degrés de liberté ne changent pas d'un point à l'autre. Le point
suivant démarre à chaud des valeurs de connexions du dernier point
``ok`` (jamais d'un point en échec), injectées comme
``initial_guesses`` hors propriétés déjà imposées ; ``s`` est exclu
(lecture seule côté TESPy, ``s0`` lève ``TypeError``). Un point qui
échoue est rapporté avec son statut et sans valeurs : jamais
interpolé, jamais inventé. Bornes : nombre de points et budget de
temps total (points restants alors ``skipped``), annulation
coopérative entre les points.
"""

from __future__ import annotations

import copy
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from r718_cycles.modeler.conditions import (
    ConditionsError,
    apply_conditions,
    owned_specs,
    template_declaration,
)
from r718_cycles.modeler.json_model import solve_json_model
from r718_cycles.modeler.validation import _is_number

MAX_SWEEP_POINTS = 64
DEFAULT_TIME_BUDGET_S = 300.0
MAX_TIME_BUDGET_S = 1800.0

# Propriétés acceptées comme valeurs initiales TESPy (val0) ; ``s`` est
# en lecture seule ("result-only") et lève une TypeError à la pose.
_GUESSABLE_FLUID = ("T", "p", "h", "m", "x")
_GUESSABLE_POWER = ("E",)


class SweepSpecError(ValueError):
    """Spécification de balayage invalide (jamais une erreur de solveur)."""


def validate_sweep_spec(
    model: Any, vary: Any, values: Any, conditions: Any = None
) -> None:
    """Valide (modèle, entrée variée, valeurs) avant tout balayage.

    Rôle : rejeter tôt (API 422) ce qui rendrait le balayage invalide :
    moins d'une ou plus de ``MAX_SWEEP_POINTS`` valeurs non numériques
    ou non finies ; entrée variée inconnue ou absente du modèle de base
    (paramètre non imposé, spécification absente ou non scalaire).

    Entrées (unités) : ``model``/``vary``/``values`` candidats (tout
    type accepté, les écarts deviennent ``SweepSpecError``).

    Sorties (unités) : aucune ; ``SweepSpecError`` sinon.
    """
    if not isinstance(model, Mapping) or not isinstance(model.get("components"), list) or not isinstance(model.get("connections"), list):
        raise SweepSpecError("model must be an object with 'components' and 'connections' lists")
    if not isinstance(values, list) or not values:
        raise SweepSpecError("values must be a non-empty list of finite numbers")
    if len(values) > MAX_SWEEP_POINTS:
        raise SweepSpecError(f"at most {MAX_SWEEP_POINTS} sweep points are allowed")
    if not all(_is_number(value) for value in values):
        raise SweepSpecError("every sweep value must be a finite number")
    if not isinstance(vary, Mapping):
        raise SweepSpecError("vary must be an object {kind, ...}")
    kind = vary.get("kind")
    if kind == "component_parameter":
        component = _find(model["components"], vary.get("component"), "component")
        parameter = vary.get("parameter")
        parameters = component.get("parameters") if isinstance(component, Mapping) else None
        if not isinstance(parameter, str) or not isinstance(parameters, Mapping) or not _is_number(parameters.get(parameter)):
            raise SweepSpecError(f"parameter {parameter!r} is not set on component {vary.get('component')!r}: vary an existing input")
    elif kind == "connection_specification":
        connection = _find(model["connections"], vary.get("connection"), "connection")
        prop = vary.get("property")
        specifications = connection.get("specifications") if isinstance(connection, Mapping) else None
        if not isinstance(prop, str) or not isinstance(specifications, Mapping) or not _is_number(specifications.get(prop)):
            raise SweepSpecError(f"specification {prop!r} is not set (numerically) on connection {vary.get('connection')!r}: vary an existing input")
        owned = {(entry["connection"], entry["property"]) for entry in owned_specs(model.get("name"))}
        if (vary.get("connection"), prop) in owned:
            fields = ", ".join(
                field["key"] for field in (template_declaration(model.get("name")) or {}).get("fields", [])
            )
            raise SweepSpecError(
                f"specification {vary.get('connection')!r}.{prop!r} is owned by the "
                f"conditions adapter of template {model.get('name')!r}: sweep a condition "
                f"instead (kind='condition', one of {fields})"
            )
    elif kind == "condition":
        _validate_condition_vary(model, vary, values, conditions)
    else:
        raise SweepSpecError(f"unknown vary kind {kind!r}: expected 'component_parameter', 'connection_specification' or 'condition'")


def _validate_condition_vary(
    model: Mapping[str, Any], vary: Mapping[str, Any], values: list[Any], conditions: Any
) -> None:
    """Valide une variation de condition : base complète, champ déclaré, grille adaptable.

    Chaque valeur de la grille est essayée par l'adaptateur unique
    (``apply_conditions`` sur la base fournie) : toute valeur qui
    rendrait les conditions invalides rejette le balayage entier avec
    la valeur fautive nommée, plutôt qu'un point en échec muet.
    """
    name = vary.get("name")
    declaration = template_declaration(model.get("name"))
    if declaration is None:
        raise SweepSpecError(
            f"template {model.get('name')!r} declares no operating conditions: "
            "condition sweeps need a conditions-supported template"
        )
    field_keys = [field["key"] for field in declaration["fields"]]
    if name not in field_keys:
        raise SweepSpecError(
            f"unknown condition {name!r} for template {model.get('name')!r}: "
            f"expected one of {', '.join(field_keys)}"
        )
    if not isinstance(conditions, Mapping):
        raise SweepSpecError(
            "sweeping a condition requires the base 'conditions' object "
            f"(fields: {', '.join(field_keys)})"
        )
    for value in values:
        trial = dict(conditions)
        trial[name] = float(value)
        try:
            apply_conditions(model, trial)
        except ConditionsError as exc:
            raise SweepSpecError(
                f"sweep value {name}={float(value)!r} makes the conditions invalid: {exc}"
            ) from exc


def _find(entries: list[Any], entry_id: Any, role: str) -> Mapping[str, Any]:
    """Entrée du modèle par id, ou ``SweepSpecError`` structurée."""
    for entry in entries:
        if isinstance(entry, Mapping) and entry.get("id") == entry_id:
            return entry
    raise SweepSpecError(f"unknown {role} {entry_id!r}")


def _apply_variation(point_model: dict[str, Any], vary: Mapping[str, Any], value: float) -> None:
    """Pose la valeur variée dans la copie du point (modèle déjà validé)."""
    if vary["kind"] == "component_parameter":
        for component in point_model["components"]:
            if component["id"] == vary["component"]:
                component.setdefault("parameters", {})[vary["parameter"]] = value
                return
    else:
        for connection in point_model["connections"]:
            if connection["id"] == vary["connection"]:
                connection.setdefault("specifications", {})[vary["property"]] = value
                return


def _point_model(
    model: Mapping[str, Any],
    vary: Mapping[str, Any],
    value: float,
    conditions: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Modèle d'un point : copie profonde variée, ou conditions adaptées par l'adaptateur unique.

    ``apply_conditions`` copie déjà le modèle : la base n'est jamais
    mutée et chaque point repart des mêmes specs de base, seules les
    conditions (et donc les specs owned) changent.
    """
    if vary["kind"] == "condition":
        trial = dict(conditions or {})
        trial[str(vary["name"])] = value
        return apply_conditions(model, trial)["model"]
    point_model = copy.deepcopy(model)
    _apply_variation(point_model, vary, value)
    return point_model


def _warm_start(point_model: dict[str, Any], solved_connections: Mapping[str, Any]) -> None:
    """Injecte les valeurs résolues du dernier point ``ok`` comme val0.

    Les propriétés déjà imposées par une spécification sont sautées
    (la validation les rejette comme guesses) et ``s`` est exclu
    (lecture seule côté TESPy). Remplace les guesses de l'utilisateur
    dans la copie : le démarrage à chaud prime, point par point.
    """
    for connection in point_model["connections"]:
        solved = solved_connections.get(connection["id"]) or {}
        guessable = _GUESSABLE_POWER if connection.get("kind", "fluid") == "power" else _GUESSABLE_FLUID
        specified = set((connection.get("specifications") or {}).keys())
        guesses = {
            name: solved[name]
            for name in guessable
            if isinstance(solved.get(name), (int, float)) and name not in specified
        }
        if guesses:
            connection["initial_guesses"] = guesses


def _skipped_point(index: int, value: float, reason: str) -> dict[str, Any]:
    """Point non tenté (annulation ou budget épuisé) : statut explicite."""
    return {
        "index": index, "value": value, "status": "skipped", "reason": reason,
        "connections": {}, "components": {}, "performance": {},
    }


def run_sweep(
    model: Mapping[str, Any],
    vary: Mapping[str, Any],
    values: Sequence[float],
    *,
    catalog: Mapping[str, Any] | None = None,
    point_timeout_s: float | None = None,
    time_budget_s: float = DEFAULT_TIME_BUDGET_S,
    should_cancel: Callable[[], bool] | None = None,
    on_point: Callable[[dict[str, Any]], None] | None = None,
    conditions: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Balaye une entrée du modèle, point par point, sans jamais le muter.

    Rôle : pour chaque valeur, copier profondément le modèle, y poser
    l'entrée variée, y injecter le démarrage à chaud du dernier point
    ``ok`` puis résoudre via ``solve_json_model`` (validation catalogue
    comprise). L'annulation et le budget de temps sont examinés entre
    les points ; les points restants sont alors ``skipped`` avec la
    raison. ``on_point`` est appelé après chaque point (progression
    pour les tâches asynchrones de la couche API).

    Entrées (unités) : ``model`` JSON (jamais muté) ; ``vary`` validé
    par ``validate_sweep_spec`` ; ``values`` en unités SI de l'entrée ;
    ``conditions`` (SI) requis si ``vary`` est une condition ;
    ``point_timeout_s`` borne par point ; ``time_budget_s`` budget
    total du balayage (secondes).

    Sorties (unités) : ``{status, n_points, points}`` où status vaut
    ``ok`` (tous les points tentés), ``cancelled`` ou ``timeout`` ;
    chaque point porte ``{index, value, status, reason, connections,
    components, performance}`` — valeurs uniquement si le point est
    ``ok``, statut explicite sinon (échec ou ``skipped``).

    Équations : celles des composants TESPy, via ``solve_json_model`` ;
    le démarrage à chaud ne change que les valeurs initiales.

    Hypothèses : ``model``/``vary``/``values`` conformes à
    ``validate_sweep_spec`` (``SweepSpecError`` sinon).

    Limites : le temps est examiné entre les points (un point isolé
    borne par ``point_timeout_s``) ; le démarrage à chaud ne garantit
    pas la convergence, seulement les mêmes solutions une fois convergé.

    Statuts : voir Sorties ; aucun nombre hors réponse du solveur.

    Références : ``r718_cycles.modeler.json_model.solve_json_model``.
    """
    validate_sweep_spec(model, vary, values, conditions)
    points: list[dict[str, Any]] = []
    last_ok_connections: dict[str, Any] | None = None
    started = time.monotonic()
    status = "ok"
    stop: tuple[str, str] | None = None
    for index, raw_value in enumerate(values):
        value = float(raw_value)
        if stop is None and should_cancel is not None and should_cancel():
            stop = ("cancelled", "cancelled by request")
        if stop is None and time.monotonic() - started > time_budget_s:
            stop = ("timeout", f"time budget of {time_budget_s} seconds exhausted")
        if stop is not None:
            status = stop[0]
            point = _skipped_point(index, value, stop[1])
        else:
            point_model = _point_model(model, vary, value, conditions)
            if last_ok_connections is not None:
                _warm_start(point_model, last_ok_connections)
            result = solve_json_model(point_model, catalog, timeout_s=point_timeout_s)
            point = {
                "index": index, "value": value, "status": result["status"], "reason": result["reason"],
                "connections": result["connections"], "components": result["components"],
                "performance": result.get("performance", {}),
            }
            if result["status"] == "ok":
                last_ok_connections = result["connections"]
        points.append(point)
        if on_point is not None:
            on_point(point)
    return {"status": status, "n_points": len(values), "points": points}
