"""Catalogue introspectif des composants TESPy (spike modélisateur graphique).

Le catalogue est entièrement dérivé par introspection de TESPy 0.12.4
épinglé et du paquet d'éjecteurs maison : classes de
``tespy.components``, ports fluide et puissance déclarés par les
méthodes ``inlets``/``outlets``/``powerinlets``/``poweroutlets`` des
instances, paramètres de ``get_parameters`` (quantité, unité SI de
``tespy.tools.units.SI_UNITS``, bornes ``min_val``/``max_val`` des
conteneurs). Aucune liste de composants n'est écrite à la main : les
deux éjecteurs maison sont découverts comme sous-classes de
``EjectorBase`` dans les modules du paquet ``ejector_tespy``.

Limites mesurées : les bornes TESPy sont souvent les bornes larges
par défaut du conteneur (±1e12) quand le composant n'en déclare pas
de plus serrées ; les ports des nœuds à nombre variable (``Merge``,
``Splitter``, ``PowerBus``) dépendent des arguments de construction
(``num_in``/``num_out``), le catalogue les lit sur une instance aux
valeurs par défaut et rapporte ces valeurs. Les constructeurs TESPy
sont tous de la forme ``(label, **kwargs)`` : les arguments de
construction admis sont les noms des paramètres de l'instance
(mesuré : ``eta_s``, ``num_out``, ``eta_nozzle`` acceptés à la
construction), exposés comme ``constructor_arguments`` pour que la
validation du modèle reste entièrement pilotée par le catalogue.
"""

from __future__ import annotations

import importlib
import inspect
import math
import pkgutil
from typing import Any

import tespy
from tespy import components as _tespy_components
from tespy.connections import Connection, PowerConnection
from tespy.tools.units import SI_UNITS

import r718_cycles.components.ejector_tespy as _ejector_pkg
from r718_cycles.components.ejector_tespy.base import EjectorBase


def discover_component_classes() -> dict[str, type]:
    """Découvre les classes de composants disponibles, sans liste manuelle.

    Rôle :
        Scanner ``tespy.components`` (classes dont le module commence
        par ``tespy.components``) et le paquet
        ``r718_cycles.components.ejector_tespy`` (sous-classes de
        ``EjectorBase`` définies dans ses modules, hors la base
        abstraite elle-même) pour bâtir le registre nom -> classe
        utilisé par le catalogue et par le constructeur JSON.

    Entrées (unités) :
        Aucune.

    Sorties (unités) :
        Dictionnaire nom de classe -> classe, trié par nom.

    Équations :
        Aucune : introspection ``inspect``/``pkgutil`` seule.

    Hypothèses :
        TESPy 0.12.4 épinglé expose ses composants dans
        ``tespy.components`` ; les éjecteurs maison héritent de
        ``EjectorBase`` et vivent dans le paquet ``ejector_tespy``.

    Limites :
        Un composant tiers non importé dans ces deux périmètres
        n'est pas découvert ; l'enregistrement explicite reste un
        point d'extension du modélisateur (voir le rapport du spike).

    Statuts :
        Sans objet : aucun statut, le registre est un conteneur.

    Références :
        ``tespy.components`` (0.12.4) ;
        ``r718_cycles.components.ejector_tespy``.
    """
    registry: dict[str, type] = {}
    for name, obj in sorted(vars(_tespy_components).items()):
        if inspect.isclass(obj) and obj.__module__.startswith("tespy.components"):
            registry[name] = obj
    for mod_info in pkgutil.iter_modules(_ejector_pkg.__path__):
        module = importlib.import_module(f"{_ejector_pkg.__name__}.{mod_info.name}")
        for name, obj in sorted(vars(module).items()):
            if (
                inspect.isclass(obj)
                and issubclass(obj, EjectorBase)
                and obj is not EjectorBase
                and obj.__module__ == module.__name__
            ):
                registry[name] = obj
    return dict(sorted(registry.items()))


def _finite(value: Any) -> float | None:
    """Convertit une borne candidate en float fini, sinon ``None``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _parameter_entry(container: Any) -> dict[str, Any]:
    """Décrit un conteneur TESPy : quantité, unité SI, bornes."""
    quantity = getattr(container, "quantity", None)
    unit = getattr(container, "unit", None)
    return {
        "quantity": quantity,
        "si_unit": SI_UNITS.get(quantity) if isinstance(quantity, str) else None,
        "unit": unit if isinstance(unit, str) and unit else None,
        "min": _finite(getattr(container, "min_val", None)),
        "max": _finite(getattr(container, "max_val", None)),
    }


def _instantiate(cls: type) -> Any | None:
    """Instancie une classe avec son libellé seul, repli générique si requis.

    Les arguments requis sans défaut autres que ``num_in``/``num_out``
    (valeur 2, règle générique pour les nœuds) rendent l'instance
    indisponible : le catalogue rapporte alors l'erreur au lieu
    d'inventer des valeurs.
    """
    label = f"catalog_{cls.__name__}"
    try:
        return cls(label)
    except Exception:
        pass
    kwargs: dict[str, Any] = {}
    for pname, param in inspect.signature(cls.__init__).parameters.items():
        if pname in ("self", "label") or param.default is not inspect.Parameter.empty:
            continue
        if pname in ("num_in", "num_out"):
            kwargs[pname] = 2
        else:
            return None
    try:
        return cls(label, **kwargs)
    except Exception:
        return None


def _port_names(instance: Any, method: str, count_attr: str | None, prefix: str) -> list[str]:
    """Lit les ports par la méthode TESPy, repli compté si elle exige une instance."""
    fn = getattr(instance, method, None)
    if fn is not None:
        try:
            names = fn()
            if isinstance(names, list):
                return [str(n) for n in names]
        except Exception:
            pass
    if count_attr is None:
        return []
    raw = getattr(instance, count_attr, None)
    count = getattr(raw, "val", raw)
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        return []
    return [f"{prefix}{i + 1}" for i in range(count)]


def _component_entry(name: str, cls: type) -> dict[str, Any]:
    """Décrit une classe : module, ports fluide/puissance, paramètres."""
    entry: dict[str, Any] = {
        "name": name,
        "module": cls.__module__,
        "fluid_inlets": [],
        "fluid_outlets": [],
        "power_inlets": [],
        "power_outlets": [],
        "parameters": {},
        "constructor_arguments": [],
        "instantiation_error": None,
    }
    instance = _instantiate(cls)
    if instance is None:
        entry["instantiation_error"] = "could not instantiate with label/defaults"
        return entry
    entry["fluid_inlets"] = _port_names(instance, "inlets", "num_in", "in")
    entry["fluid_outlets"] = _port_names(instance, "outlets", "num_out", "out")
    entry["power_inlets"] = _port_names(instance, "powerinlets", None, "power_in")
    entry["power_outlets"] = _port_names(instance, "poweroutlets", None, "power_out")
    counts: dict[str, Any] = {}
    for attr in ("num_in", "num_out"):
        raw = getattr(instance, attr, None)
        value = getattr(raw, "val", raw)
        if isinstance(value, int) and not isinstance(value, bool):
            counts[attr] = value
    if counts:
        entry["port_count_defaults"] = counts
    try:
        params = instance.get_parameters()
    except Exception as exc:  # catalogue : rapporter, ne pas planter
        entry["instantiation_error"] = f"get_parameters failed: {exc}"
        return entry
    entry["parameters"] = {k: _parameter_entry(v) for k, v in sorted(params.items())}
    # Constructeurs TESPy (label, **kwargs) : les arguments admis sont
    # les noms de paramètres de l'instance (voir docstring du module).
    entry["constructor_arguments"] = [
        {"name": name, **params} for name, params in entry["parameters"].items()
    ]
    return entry


def _connection_entry(kind: str) -> dict[str, Any]:
    """Décrit les propriétés spécifiables d'un type de connexion TESPy.

    Chaque propriété porte son genre de valeur (``number`` scalaire,
    ``composition`` pour le ``fluid`` en fractions) ; les propriétés
    d'état TESPy (``_state_specifications`` de l'instance : deux
    suffisent à fixer l'état fluide) sont rapportées quand elles
    existent, pour guider la saisie des spécifications.
    """
    if kind == "power":
        source = _tespy_components.PowerSource("catalog_power_source")
        target = _tespy_components.PowerSink("catalog_power_sink")
        conn = PowerConnection(source, "power", target, "power", label="catalog_power")
    else:
        source = _tespy_components.SimpleHeatExchanger("catalog_hx_a")
        target = _tespy_components.SimpleHeatExchanger("catalog_hx_b")
        conn = Connection(source, "out1", target, "in1", label="catalog_fluid")
    properties = {
        name: _parameter_entry(container)
        for name, container in sorted(conn.property_data.items())
    }
    for prop_name, prop_entry in properties.items():
        # 'fluid' est une composition (dict de fractions), le reste des scalaires.
        prop_entry["value_kind"] = "composition" if prop_name == "fluid" else "number"
    entry: dict[str, Any] = {"kind": kind, "specifiable_properties": properties}
    state_specs = getattr(conn, "_state_specifications", None)
    if isinstance(state_specs, (list, tuple)):
        # Propriétés d'état TESPy : deux suffisent (+ composition) à fixer l'état.
        entry["state_properties"] = [str(n) for n in state_specs if str(n) in properties]
    return entry


def generate_catalog() -> dict[str, Any]:
    """Génère le catalogue complet des composants et connexions TESPy.

    Rôle :
        Découvrir les classes (voir ``discover_component_classes``),
        instancier chacune aux valeurs par défaut pour lire ports
        (fluide et puissance) et paramètres, et décrire les
        propriétés spécifiables des connexions fluide et puissance.

    Entrées (unités) :
        Aucune.

    Sorties (unités) :
        Dictionnaire sérialisable JSON : version TESPy, nombre de
        composants, entrées par nom de classe (module, ports,
        paramètres avec quantité/unité SI/bornes, arguments de
        construction admis, erreur d'instanciation éventuelle) et
        connexions.

    Équations :
        Aucune : introspection seule.

    Hypothèses :
        TESPy 0.12.4 épinglé ; unités SI de référence de
        ``tespy.tools.units.SI_UNITS``.

    Limites :
        Bornes souvent celles, larges, du conteneur quand le
        composant n'en déclare pas ; ports des nœuds à nombre
        variable lus aux valeurs par défaut de construction.

    Statuts :
        Sans objet : conteneur ; les échecs d'instanciation sont
        rapportés dans l'entrée concernée, jamais masqués.

    Références :
        ``tespy.components``, ``tespy.connections``,
        ``tespy.tools.units`` (0.12.4).
    """
    registry = discover_component_classes()
    components = {name: _component_entry(name, cls) for name, cls in registry.items()}
    return {
        "tespy_version": getattr(tespy, "__version__", None),
        "component_count": len(components),
        "components": components,
        "connections": {
            "Connection": _connection_entry("fluid"),
            "PowerConnection": _connection_entry("power"),
        },
    }


__all__ = ["discover_component_classes", "generate_catalog"]
