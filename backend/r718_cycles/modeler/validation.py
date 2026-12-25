"""Validation structurelle d'un modèle JSON du modélisateur, pilotée par le catalogue.

Cette validation est la barrière de sécurité entre l'entrée
utilisateur (API) et le constructeur TESPy : elle ne construit
aucun réseau et n'instancie aucun composant. Règles appliquées,
toutes dérivées du catalogue introspectif (``catalog.generate_catalog``)
ou de limites explicites :

- les types de composants doivent figurer au catalogue : aucun
  module ni classe nommé par l'entrée n'est jamais importé, le
  constructeur ne résout les types que dans son registre interne ;
- les arguments de construction et les paramètres imposés doivent
  figurer dans les listes du catalogue de l'entrée concernée, avec
  des valeurs numériques finies (``num_in``/``num_out`` entiers
  bornés) ;
- les extrémités de connexion doivent nommer un composant du modèle
  et un port réel pour le genre de connexion (fluide ou puissance),
  compte tenu des nombres de ports construits ;
- les spécifications de connexion doivent figurer dans les
  propriétés spécifiables du catalogue (``fluid`` en composition
  numérique composée à part) ;
- les équations utilisateur sont rejetées sans exception tant
  qu'aucun analyseur à liste blanche n'existe : aucune expression
  fournie par l'entrée n'est évaluée, nulle part ;
- la taille du modèle est limitée (composants, connexions,
  longueurs de texte, nombre d'erreurs rapportées).

Chaque problème produit une erreur structurée
``{"kind", "message", "component_id", "connection_id", "field"}``
pointant le composant ou la connexion fautif quand il est connu.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from tespy.tools.units import SI_UNITS

MAX_COMPONENTS = 100
MAX_CONNECTIONS = 300
MAX_PORT_COUNT = 64
MAX_TEXT_LEN = 128
MAX_ERRORS = 50

LIMITS: dict[str, int] = {"max_components": MAX_COMPONENTS, "max_connections": MAX_CONNECTIONS, "max_errors_reported": MAX_ERRORS}


def _error(
    kind: str,
    message: str,
    component_id: str | None = None,
    connection_id: str | None = None,
    field: str | None = None,
) -> dict[str, Any]:
    """Assemble une erreur structurée de validation."""
    return {
        "kind": kind,
        "message": message,
        "component_id": component_id,
        "connection_id": connection_id,
        "field": field,
    }


def _is_number(value: Any) -> bool:
    """Vrai pour un nombre JSON fini (les booléens sont exclus)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _is_count(value: Any) -> bool:
    """Vrai pour un nombre de ports entier dans les limites admises."""
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_PORT_COUNT


def _is_short_text(value: Any) -> bool:
    """Vrai pour un texte non vide de longueur limitée."""
    return isinstance(value, str) and 0 < len(value) <= MAX_TEXT_LEN


def _counted_ports(prefix: str, count: int) -> list[str]:
    """Noms de ports comptés : ``in1``..``inN`` ou ``power_in1``.."""
    return [f"{prefix}{i + 1}" for i in range(count)]


def _effective_ports(
    entry: Mapping[str, Any],
    constructor: Mapping[str, Any],
    kind: str,
    direction: str,
) -> list[str]:
    """Ports réels d'un composant pour un genre et un sens donnés.

    Les nœuds à nombre variable (``Merge``, ``Splitter``) régénèrent
    leurs ports fluide depuis ``num_in``/``num_out`` de construction ;
    ``PowerBus`` n'a que des ports de puissance comptés de la même
    façon. Hors ces cas, la liste du catalogue fait foi.
    """
    if entry.get("name") == "PowerBus":
        if kind != "power":
            return []
        key = "num_in" if direction == "in" else "num_out"
        defaults = entry.get("port_count_defaults") or {}
        count = constructor.get(key, defaults.get(key, 0))
        prefix = "power_in" if direction == "in" else "power_out"
        return _counted_ports(prefix, count) if _is_count(count) else []
    if kind == "power":
        key = "power_inlets" if direction == "in" else "power_outlets"
        return [str(p) for p in entry.get(key, [])]
    key = "num_in" if direction == "in" else "num_out"
    if key in constructor:
        count = constructor[key]
        prefix = "in" if direction == "in" else "out"
        return _counted_ports(prefix, count) if _is_count(count) else []
    key = "fluid_inlets" if direction == "in" else "fluid_outlets"
    return [str(p) for p in entry.get(key, [])]


def validate_model(model: Any, catalog: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Valide un modèle JSON contre le catalogue ; erreurs structurées.

    Rôle :
        Appliquer toutes les règles du docstring de module sans
        construire de réseau TESPy, et rapporter chaque problème
        avec le composant ou la connexion fautif quand il est connu.

    Entrées (unités) :
        ``model`` : donnée JSON candidate (tout type est accepté en
        entrée, les types incorrects deviennent des erreurs) ;
        ``catalog`` : catalogue introspectif (unités SI pour les
        clés ``units``).

    Sorties (unités) :
        Liste d'erreurs ``{"kind", "message", "component_id",
        "connection_id", "field"}`` ; vide si le modèle est valide.
        La liste est plafonnée à ``MAX_ERRORS`` entrées.

    Équations :
        Aucune : contrôles structurels et recherches au catalogue.

    Hypothèses :
        Le catalogue vient de ``generate_catalog`` (schéma complet) ;
        un catalogue partiel dégrade les contrôles *_de* port en
        listes vides plutôt qu'en exception.

    Limites :
        La complétude des spécifications (modèle sous/sur-spécifié)
        n'est pas jugée ici : c'est le diagnostic du solveur.

    Statuts :
        Aucun statut propre : la liste vide vaut validation.

    Références :
        ``catalog.generate_catalog`` ; ``tespy.tools.units.SI_UNITS``.
    """
    errors: list[dict[str, Any]] = []

    def add(error: dict[str, Any]) -> None:
        if len(errors) < MAX_ERRORS:
            errors.append(error)

    if not isinstance(model, Mapping):
        return [_error("invalid_model", "model must be a JSON object", field="model")]
    if model.get("equations"):
        add(_error(
            "user_equations_not_supported",
            "user equations are not supported yet (no whitelist parser)",
            field="equations",
        ))
    _validate_units(model.get("units"), add)
    components = model.get("components") if isinstance(model.get("components"), list) else []
    connections = model.get("connections") if isinstance(model.get("connections"), list) else []
    if not components:
        add(_error("invalid_components", "model must provide a non-empty 'components' list", field="components"))
    if not connections:
        add(_error("invalid_connections", "model must provide a non-empty 'connections' list", field="connections"))
    if len(components) > MAX_COMPONENTS:
        add(_error("model_too_large", f"at most {MAX_COMPONENTS} components are allowed", field="components"))
    if len(connections) > MAX_CONNECTIONS:
        add(_error("model_too_large", f"at most {MAX_CONNECTIONS} connections are allowed", field="connections"))
    known = _validate_components(components, catalog, add)
    _validate_connections(connections, catalog, known, add)
    # Import paresseux : ``performance`` importe les helpers de ce module
    # et le budget de lignes (300) interdit l'inverse au niveau module.
    from r718_cycles.modeler.performance import validate_performance

    validate_performance(model.get("performance"), known, add)
    return errors


def _validate_units(units: Any, add: Any) -> None:
    """Contrôle le champ ``units`` : clés quantités connues, valeurs texte."""
    if units is None:
        return
    if not isinstance(units, Mapping):
        add(_error("invalid_units", "'units' must be an object", field="units"))
        return
    for key, value in units.items():
        if key not in SI_UNITS:
            add(_error("unknown_unit_quantity", f"unknown unit quantity {key!r}", field=f"units.{key}"))
        elif not _is_short_text(value):
            add(_error("invalid_unit", f"unit for {key!r} must be a short string", field=f"units.{key}"))


def _validate_components(
    components: list[Any], catalog: Mapping[str, Any], add: Any
) -> dict[str, dict[str, Any]]:
    """Contrôle les composants ; rend ``id -> {entry, constructor}`` connus."""
    catalog_components = catalog.get("components") or {}
    known: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()
    seen_labels: set[str] = set()
    for index, spec in enumerate(components):
        field = f"components[{index}]"
        if not isinstance(spec, Mapping):
            add(_error("invalid_component", "component must be an object", field=field))
            continue
        comp_id = spec.get("id")
        if not _is_short_text(comp_id):
            add(_error("invalid_component_id", "component 'id' must be a short non-empty string", field=f"{field}.id"))
            comp_id = None
        elif comp_id in seen_ids:
            add(_error("duplicate_component_id", f"duplicate component id {comp_id!r}", component_id=comp_id, field=f"{field}.id"))
            comp_id = None
        else:
            seen_ids.add(comp_id)
        label = spec.get("label", comp_id)
        if label is not None and not _is_short_text(label):
            add(_error("invalid_label", "component 'label' must be a short string", component_id=comp_id, field=f"{field}.label"))
            label = comp_id
        if isinstance(label, str) and label in seen_labels and comp_id is not None:
            add(_error("duplicate_label", f"duplicate component label {label!r}", component_id=comp_id, field=f"{field}.label"))
        if isinstance(label, str):
            seen_labels.add(label)
        entry = None
        comp_type = spec.get("type")
        if not isinstance(comp_type, str):
            add(_error("invalid_component_type", "component 'type' must be a string", component_id=comp_id, field=f"{field}.type"))
        else:
            entry = catalog_components.get(comp_type)
            if entry is None:
                add(_error("unknown_component_type", f"unknown component type {comp_type!r}: not in catalog", component_id=comp_id, field=f"{field}.type"))
            elif entry.get("instantiation_error"):
                add(_error("component_not_instantiable", f"component type {comp_type!r} cannot be instantiated: {entry['instantiation_error']}", component_id=comp_id, field=f"{field}.type"))
                entry = None
        constructor = _validate_constructor(spec.get("constructor"), entry, comp_id, field, add)
        _validate_parameters(spec.get("parameters"), entry, comp_id, field, add)
        _validate_position(spec.get("position"), comp_id, field, add)
        if comp_id is not None and entry is not None:
            known[comp_id] = {"entry": entry, "constructor": constructor}
    return known


def _validate_constructor(
    constructor: Any, entry: Mapping[str, Any] | None, comp_id: str | None, field: str, add: Any
) -> dict[str, Any]:
    """Contrôle les arguments de construction contre la liste du catalogue."""
    if constructor is None:
        return {}
    if not isinstance(constructor, Mapping):
        add(_error("invalid_constructor", "'constructor' must be an object", component_id=comp_id, field=f"{field}.constructor"))
        return {}
    allowed = {}
    if entry is not None:
        allowed = {str(a.get("name")): a for a in entry.get("constructor_arguments", [])}
    clean: dict[str, Any] = {}
    for key, value in constructor.items():
        sub = f"{field}.constructor.{key}"
        if entry is not None and key not in allowed:
            add(_error("unknown_constructor_argument", f"unknown constructor argument {key!r} for {entry.get('name')!r}", component_id=comp_id, field=sub))
            continue
        if key in ("num_in", "num_out"):
            if not _is_count(value):
                add(_error("invalid_constructor_argument", f"'{key}' must be an integer between 0 and {MAX_PORT_COUNT}", component_id=comp_id, field=sub))
                continue
        elif not _is_number(value):
            add(_error("invalid_constructor_argument", f"constructor argument {key!r} must be a finite number", component_id=comp_id, field=sub))
            continue
        clean[key] = value
    return clean


def _validate_parameters(
    parameters: Any, entry: Mapping[str, Any] | None, comp_id: str | None, field: str, add: Any
) -> None:
    """Contrôle les paramètres imposés contre ceux du catalogue."""
    if parameters is None:
        return
    if not isinstance(parameters, Mapping):
        add(_error("invalid_parameters", "'parameters' must be an object", component_id=comp_id, field=f"{field}.parameters"))
        return
    allowed = set(entry.get("parameters", {})) if entry is not None else None
    for key, value in parameters.items():
        sub = f"{field}.parameters.{key}"
        if allowed is not None and key not in allowed:
            add(_error("unknown_parameter", f"unknown parameter {key!r} for {entry.get('name')!r}", component_id=comp_id, field=sub))
        elif not _is_number(value):
            add(_error("invalid_parameter_value", f"parameter {key!r} must be a finite number", component_id=comp_id, field=sub))


def _validate_position(
    position: Any, comp_id: str | None, field: str, add: Any
) -> None:
    """Contrôle une position libre ``{"x", "y"}`` numérique finie."""
    if position is None:
        return
    ok = isinstance(position, Mapping) and _is_number(position.get("x")) and _is_number(position.get("y"))
    if not ok:
        add(_error("invalid_position", "'position' must provide finite numeric 'x' and 'y'", component_id=comp_id, field=f"{field}.position"))


def _validate_endpoint(spec: Mapping[str, Any], side: str, conn_id: str | None, field: str, add: Any) -> tuple[str | None, str | None]:
    """Contrôle une extrémité ``{"component", "port"}`` ; rend ses textes."""
    endpoint = spec.get(side)
    if not isinstance(endpoint, Mapping):
        add(_error("invalid_endpoint", f"'{side}' must be an object with 'component' and 'port'", connection_id=conn_id, field=f"{field}.{side}"))
        return None, None
    comp_id, port = endpoint.get("component"), endpoint.get("port")
    if not _is_short_text(comp_id):
        add(_error("invalid_endpoint", f"'{side}.component' must be a short string", connection_id=conn_id, field=f"{field}.{side}.component"))
        comp_id = None
    if not _is_short_text(port):
        add(_error("invalid_endpoint", f"'{side}.port' must be a short string", connection_id=conn_id, field=f"{field}.{side}.port"))
        port = None
    return comp_id, port


def _validate_connections(connections: list[Any], catalog: Mapping[str, Any], known: Mapping[str, Mapping[str, Any]], add: Any) -> None:
    """Contrôle les connexions : extrémités, ports, genre, spécifications."""
    catalog_connections = catalog.get("connections") or {}
    seen_ids: set[str] = set()
    for index, spec in enumerate(connections):
        field = f"connections[{index}]"
        if not isinstance(spec, Mapping):
            add(_error("invalid_connection", "connection must be an object", field=field))
            continue
        conn_id = spec.get("id")
        if not _is_short_text(conn_id):
            add(_error("invalid_connection_id", "connection 'id' must be a short non-empty string", field=f"{field}.id"))
            conn_id = None
        elif conn_id in seen_ids:
            add(_error("duplicate_connection_id", f"duplicate connection id {conn_id!r}", connection_id=conn_id, field=f"{field}.id"))
            conn_id = None
        else:
            seen_ids.add(conn_id)
        kind = spec.get("kind", "fluid")
        if kind not in ("fluid", "power"):
            add(_error("invalid_connection_kind", "connection 'kind' must be 'fluid' or 'power'", connection_id=conn_id, field=f"{field}.kind"))
            kind = "fluid"
        src_id, src_port = _validate_endpoint(spec, "from", conn_id, field, add)
        dst_id, dst_port = _validate_endpoint(spec, "to", conn_id, field, add)
        if src_id is not None and dst_id is not None and src_id == dst_id:
            add(_error("self_connection", "a connection cannot link a component to itself", component_id=src_id, connection_id=conn_id, field=field))
        _validate_port(src_id, src_port, "out", kind, known, conn_id, f"{field}.from.port", add)
        _validate_port(dst_id, dst_port, "in", kind, known, conn_id, f"{field}.to.port", add)
        _validate_specifications(spec.get("specifications"), kind, catalog_connections, conn_id, field, add)
        _validate_guesses(spec.get("initial_guesses"), spec.get("specifications"), kind, catalog_connections, conn_id, field, add)


def _validate_port(comp_id: str | None, port: str | None, direction: str, kind: str, known: Mapping[str, Mapping[str, Any]], conn_id: str | None, field: str, add: Any) -> None:
    """Contrôle qu'un port existe pour ce composant, ce genre et ce sens."""
    if comp_id is None:
        return
    target = known.get(comp_id)
    if target is None:
        add(_error("unknown_component", f"connection references unknown component {comp_id!r}", component_id=comp_id, connection_id=conn_id, field=field))
        return
    if port is None:
        return
    entry = target["entry"]
    ports = _effective_ports(entry, target["constructor"], kind, direction)
    if port not in ports:
        add(_error("invalid_port", f"port {port!r} is not a {kind} {direction} port of {comp_id!r} ({entry.get('name')!r})", component_id=comp_id, connection_id=conn_id, field=field))


def _validate_specifications(specifications: Any, kind: str, catalog_connections: Mapping[str, Any], conn_id: str | None, field: str, add: Any) -> None:
    """Contrôle les spécifications contre les propriétés du catalogue."""
    if specifications is None:
        return
    if not isinstance(specifications, Mapping):
        add(_error("invalid_specifications", "'specifications' must be an object", connection_id=conn_id, field=f"{field}.specifications"))
        return
    entry_kind = "PowerConnection" if kind == "power" else "Connection"
    allowed = (catalog_connections.get(entry_kind) or {}).get("specifiable_properties") or {}
    for key, value in specifications.items():
        sub = f"{field}.specifications.{key}"
        if key not in allowed:
            add(_error("unknown_specification", f"unknown {kind} specification {key!r}", connection_id=conn_id, field=sub))
        elif key == "fluid" and kind == "fluid":
            _validate_fluid(value, conn_id, sub, add)
        elif not _is_number(value):
            add(_error("invalid_specification_value", f"specification {key!r} must be a finite number", connection_id=conn_id, field=sub))


def _validate_guesses(guesses: Any, specifications: Any, kind: str, catalog_connections: Mapping[str, Any], conn_id: str | None, field: str, add: Any) -> None:
    """Contrôle les valeurs initiales : numériques, distinctes des contraintes imposées."""
    if guesses is None:
        return
    if not isinstance(guesses, Mapping):
        add(_error("invalid_guesses", "'initial_guesses' must be an object", connection_id=conn_id, field=f"{field}.initial_guesses"))
        return
    entry_kind = "PowerConnection" if kind == "power" else "Connection"
    allowed = {k for k, v in ((catalog_connections.get(entry_kind) or {}).get("specifiable_properties") or {}).items() if v.get("value_kind") == "number"}
    specified = specifications.keys() if isinstance(specifications, Mapping) else ()
    for key, value in guesses.items():
        sub = f"{field}.initial_guesses.{key}"
        if key not in allowed:
            add(_error("unknown_guess", f"unknown {kind} guess {key!r}", connection_id=conn_id, field=sub))
        elif not _is_number(value):
            add(_error("invalid_guess_value", f"guess {key!r} must be a finite number", connection_id=conn_id, field=sub))
        elif key in specified:
            add(_error("guess_duplicates_constraint", f"{key!r} is already constrained; remove the constraint or the guess", connection_id=conn_id, field=sub))


def _validate_fluid(value: Any, conn_id: str | None, field: str, add: Any) -> None:
    """Contrôle une composition fluide ``{"water": 1.0}`` numérique."""
    if not isinstance(value, Mapping) or not value:
        add(_error("invalid_specification_value", "'fluid' must be a non-empty object of fractions", connection_id=conn_id, field=field))
        return
    for fluid, fraction in value.items():
        if not _is_short_text(fluid) or not _is_number(fraction) or float(fraction) < 0:
            add(_error("invalid_specification_value", f"invalid fluid fraction for {fluid!r}", connection_id=conn_id, field=f"{field}.{fluid}"))


__all__ = [
    "LIMITS",
    "MAX_COMPONENTS",
    "MAX_CONNECTIONS",
    "MAX_ERRORS",
    "validate_model",
]
