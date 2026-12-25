"""Modèle JSON générique TESPy : construction, résolution, diagnostics (spike).

Schéma du modèle (unités SI par défaut, surchargeables par le champ
``units`` transmis à ``Network.units.set_defaults``) :

- ``name`` : nom libre du modèle ;
- ``units`` (optionnel) : défauts d'unités TESPy (température, pression…) ;
- ``components`` : liste de ``{"id", "type", "label"?, "constructor"?,
  "parameters"?, "position"?}`` où ``type`` est un nom de classe du
  catalogue introspectif (``catalog.discover_component_classes``),
  ``constructor`` les arguments de construction (ex. ``num_out`` des
  nœuds), ``parameters`` les paramètres imposés par ``set_attr`` et
  ``position`` un ``{"x", "y"}`` libre destiné au futur éditeur
  graphique (ignoré par TESPy, conservé tel quel) ;
- ``connections`` : liste de ``{"id", "kind"? ("fluid" par défaut,
  "power"), "from": {"component", "port"}, "to": {"component", "port"},
  "specifications"?}`` ; les spécifications sont les propriétés TESPy
  de la connexion (``T``, ``p``, ``h``, ``m``, ``x``…, ``E`` en
  puissance), y compris un ``fluid`` en objet imbriqué ;
- ``equations`` (optionnel) : équations utilisateur
  ``{"label", "expression", "variables": {alias: {"connection",
  "variable"}}, "constants"?}`` traduites en
  ``UserDefinedEquation`` TESPy (fonction de résidu + dépendances) ;
  l'expression est évaluée côté spike avec les seules variables
  déclarées — un analyseur d'expressions restreint est un jalon de
  l'architecture proposée, pas un acquis du spike.

Le constructeur ne contient aucune topologie de cycle : les cas
fournis (``cases/*.json``) sont de simples données confrontées aux
réseaux codés en dur existants. La résolution suit le protocole des
spikes du dépôt (pas de différences finies commun sur les connexions
fluide, mode ``design``) ; aucun nombre n'est calculé hors TESPy.
"""

from __future__ import annotations

import json
import math
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tespy.connections import Connection, PowerConnection
from tespy.networks import Network
from tespy.tools.helpers import UserDefinedEquation

from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.modeler.catalog import discover_component_classes

_DEFAULT_UNITS: dict[str, str] = {
    "temperature": "K",
    "pressure": "Pa",
    "enthalpy": "J/kg",
    "power": "W",
    "heat": "W",
    "mass_flow": "kg/s",
}

_CASES_DIR = Path(__file__).resolve().parent / "cases"


@dataclass
class BuiltModel:
    """Réseau construit : network TESPy et registres par identifiant JSON."""

    network: Network
    components: dict[str, Any]
    connections: dict[str, Any]
    positions: dict[str, dict[str, float]]
    labels: dict[str, str]


def case_model(name: str) -> dict[str, Any]:
    """Charge un modèle JSON fourni avec le spike (``cases/<name>.json``)."""
    path = _CASES_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _finite_or_none(value: Any) -> float | None:
    """Float fini depuis une valeur TESPy résolue, sinon ``None``."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _json_safe(value: Any) -> Any:
    """Convertit les structures TESPy (tuples, scalaires) en données JSON."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return repr(value)


def build_network(model: Mapping[str, Any]) -> BuiltModel:
    """Construit un réseau TESPy depuis un modèle JSON validé minimalement.

    Rôle :
        Instancier les composants par le registre introspectif,
        créer les connexions fluide puis puissance (le pas de
        différences finies commun ne s'applique qu'aux connexions
        fluide), imposer spécifications de connexions et paramètres
        de composants, enregistrer les équations utilisateur.

    Entrées (unités) :
        ``model`` : mapping JSON du schéma décrit au module.

    Sorties (unités) :
        ``BuiltModel`` : réseau non résolu, composants et connexions
        par identifiant JSON, positions et libellés conservés.

    Équations :
        Celles des composants TESPy ; les équations utilisateur sont
        évaluées par ``eval`` restreint aux alias déclarés et aux
        constantes du modèle (spike uniquement).

    Hypothèses :
        Identifiants uniques ; types de composants présents dans le
        registre introspectif ; ports tels que déclarés au catalogue.

    Limites :
        Aucune validation de complétude des spécifications ici : la
        sous/sur-spécification est le fait du solveur et de ses
        diagnostics (voir ``specification_diagnostics``).

    Statuts :
        ``ValueError``/``KeyError``/exceptions TESPy si le modèle
        JSON est mal formé (type inconnu, identifiant dupliqué,
        extrémité inconnue) — erreurs de construction, pas de statut
        de résolution.

    Références :
        ``tespy.networks.Network`` (0.12.4) ;
        ``tespy.tools.helpers.UserDefinedEquation``.
    """
    if not isinstance(model.get("components"), list) or not isinstance(
        model.get("connections"), list
    ):
        raise ValueError("model must provide 'components' and 'connections' lists")
    registry = discover_component_classes()
    network = Network()
    network.units.set_defaults(**{**_DEFAULT_UNITS, **model.get("units", {})})
    network.iterinfo = False

    components: dict[str, Any] = {}
    labels: dict[str, str] = {}
    positions: dict[str, dict[str, float]] = {}
    for spec in model["components"]:
        comp_id, comp_type = spec["id"], spec["type"]
        if comp_id in components:
            raise ValueError(f"duplicate component id: {comp_id!r}")
        cls = registry.get(comp_type)
        if cls is None:
            raise ValueError(f"unknown component type: {comp_type!r}")
        label = str(spec.get("label", comp_id))
        components[comp_id] = cls(label, **spec.get("constructor", {}))
        labels[comp_id] = label
        if "position" in spec:
            pos = spec["position"]
            positions[comp_id] = {"x": float(pos["x"]), "y": float(pos["y"])}

    connections: dict[str, Any] = {}
    fluid_conns: list[Any] = []
    power_conns: list[Any] = []
    for spec in model["connections"]:
        conn_id = spec["id"]
        if conn_id in connections:
            raise ValueError(f"duplicate connection id: {conn_id!r}")
        src_id, dst_id = spec["from"]["component"], spec["to"]["component"]
        if src_id not in components or dst_id not in components:
            raise ValueError(f"connection {conn_id!r} references unknown component")
        conn_cls = PowerConnection if spec.get("kind", "fluid") == "power" else Connection
        conn = conn_cls(
            components[src_id], spec["from"]["port"],
            components[dst_id], spec["to"]["port"],
            label=str(spec.get("label", conn_id)),
        )
        connections[conn_id] = conn
        (power_conns if conn_cls is PowerConnection else fluid_conns).append(conn)
        if "specifications" in spec:
            conn.set_attr(**spec["specifications"])
    network.add_conns(*fluid_conns)
    set_mass_flow_fd_step(network)  # connexions fluide uniquement (voir spike)
    if power_conns:
        network.add_conns(*power_conns)
    for spec in model["components"]:
        if "parameters" in spec:
            components[spec["id"]].set_attr(**spec["parameters"])
    for eq in model.get("equations", []):
        _add_user_equation(network, connections, eq)
    return BuiltModel(
        network=network, components=components, connections=connections,
        positions=positions, labels=labels,
    )


def _add_user_equation(network: Network, connections: dict[str, Any], eq: Mapping[str, Any]) -> None:
    """Traduit une équation JSON en ``UserDefinedEquation`` TESPy."""
    varmap: dict[str, tuple[Any, str]] = {}
    dep_conns: list[Any] = []
    for alias, ref in eq["variables"].items():
        conn = connections[ref["connection"]]
        varmap[alias] = (conn, str(ref["variable"]))
        if conn not in dep_conns:
            dep_conns.append(conn)
    constants = {str(k): float(v) for k, v in eq.get("constants", {}).items()}
    expression = str(eq["expression"])

    def func(ude: Any) -> float:
        namespace = dict(constants)
        for alias, (conn, var) in varmap.items():
            namespace[alias] = float(getattr(conn, var).val_SI)
        return float(eval(expression, {"__builtins__": {}}, namespace))  # spike only

    def dependents(ude: Any) -> list[Any]:
        return [getattr(conn, var) for conn, var in varmap.values()]

    network.add_ude(
        UserDefinedEquation(
            str(eq["label"]), func, dependents,
            conns=dep_conns, params=dict(constants),
            infer_composition=bool(eq.get("infer_composition", True)),
        )
    )


def _extract(built: BuiltModel) -> dict[str, Any]:
    """Extrait connexions (états/puissance) et paramètres numériques résolus."""
    conn_values: dict[str, Any] = {}
    for conn_id, conn in built.connections.items():
        if isinstance(conn, PowerConnection):
            conn_values[conn_id] = {"E": _finite_or_none(conn.E.val)}
        else:
            entry = {
                var: _finite_or_none(getattr(conn, var).val)
                for var in ("T", "p", "h", "m", "x", "s")
            }
            conn_values[conn_id] = entry
    comp_values: dict[str, Any] = {}
    for comp_id, comp in built.components.items():
        values: dict[str, float] = {}
        for pname, param in comp.get_parameters().items():
            try:  # l'acces composant declenche les parametres calcules (P, Q, w...)
                resolved = getattr(comp, pname, param)
            except Exception:
                resolved = param
            number = _finite_or_none(getattr(resolved, "val_SI", None))
            if number is None:
                number = _finite_or_none(getattr(resolved, "val", None))
            if number is not None:
                values[pname] = number
        comp_values[comp_id] = values
    return {"connections": conn_values, "components": comp_values}


def _diagnostics(network: Network) -> dict[str, Any]:
    """Collecte les diagnostics TESPy structurés, sans jamais lever."""
    diag: dict[str, Any] = {"presolve_log": None, "structural_analysis": None, "topology_error": None}
    try:
        diag["presolve_log"] = _json_safe(network.get_presolve_log())
    except Exception as exc:
        diag["presolve_log"] = f"unavailable: {type(exc).__name__}: {exc}"
    try:
        diag["structural_analysis"] = _json_safe(network.get_structural_analysis())
    except Exception as exc:
        diag["structural_analysis"] = f"unavailable: {type(exc).__name__}: {exc}"
    try:
        network.check_topology()
    except Exception as exc:
        diag["topology_error"] = f"{type(exc).__name__}: {exc}"
    return diag


def solve_json_model(model: Mapping[str, Any]) -> dict[str, Any]:
    """Construit puis résout un modèle JSON ; statut explicite, jamais de nombre inventé.

    Statuts du spike : ``ok`` (convergé, valeurs extraites),
    ``not_converged`` (échec ou non-convergence TESPy, diagnostics de
    spécification joints), ``build_error`` (modèle JSON mal formé).
    """
    try:
        built = build_network(model)
    except Exception as exc:
        return {
            "status": "build_error", "reason": f"{type(exc).__name__}: {exc}",
            "converged": False, "connections": {}, "components": {},
            "positions": {}, "diagnostics": None,
        }
    error: Exception | None = None
    try:
        built.network.solve(mode="design")
    except Exception as exc:  # diagnostic TESPy conservé tel quel
        error = exc
    if error is not None or not built.network.converged:
        reason = (
            f"{type(error).__name__}: {error}" if error is not None
            else "TESPy solver did not converge"
        )
        return {
            "status": "not_converged", "reason": reason,
            "converged": False, "connections": {}, "components": {},
            "positions": built.positions, "diagnostics": _diagnostics(built.network),
        }
    extracted = _extract(built)
    return {
        "status": "ok", "reason": None, "converged": True,
        "connections": extracted["connections"], "components": extracted["components"],
        "positions": built.positions, "diagnostics": _diagnostics(built.network),
    }


def specification_diagnostics(model: Mapping[str, Any]) -> dict[str, Any]:
    """Expose ce que TESPy diagnostique sur un modèle sous/sur-spécifié.

    Construit le réseau, tente la résolution et rapporte l'erreur du
    solveur (message comptable : variables/équations, réduction par
    pré-solution), le journal de pré-solution structuré, l'analyse
    structurelle (blocs sous-déterminés) et le contrôle de topologie.
    """
    result = solve_json_model(model)
    return {
        "status": result["status"],
        "converged": result["converged"],
        "reason": result["reason"],
        "error_type": (
            result["reason"].split(":", 1)[0] if result["reason"] else None
        ),
        "diagnostics": result["diagnostics"],
    }


def export_import_probe(model: Mapping[str, Any]) -> dict[str, Any]:
    """Exporte puis réimporte le réseau via le JSON natif TESPy, et compare.

    Rapport (spike) : classes des composants après import (module
    complet, conservation des composants personnalisés), convergence
    avant/après, et écart maximal sur la variable primaire des
    connexions (``m`` en fluide, ``E`` en puissance). Toute exception
    d'export/import est rapportée, jamais masquée.
    """
    report: dict[str, Any] = {
        "status": "ok", "reason": None, "components": {},
        "custom_preserved": None, "converged_before": None,
        "converged_after": None, "max_abs_difference": None,
    }
    try:
        built = build_network(model)
        built.network.solve(mode="design")
        report["converged_before"] = bool(built.network.converged)
        before = _extract(built)
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "export.json")
            built.network.export(path)
            imported = Network.from_json(path)
        report["converged_after"] = None
        imported.solve(mode="design")
        report["converged_after"] = bool(imported.converged)
        custom_ok = True
        for comp_id in built.components:
            label = built.labels[comp_id]
            cls = type(imported.get_comp(label))
            is_custom = cls.__module__.startswith("r718_cycles.")
            report["components"][comp_id] = {
                "label": label, "class": f"{cls.__module__}.{cls.__name__}",
                "custom": is_custom,
            }
            if is_custom and cls.__module__ + "." + cls.__name__ not in (
                f"{type(built.components[comp_id]).__module__}."
                f"{type(built.components[comp_id]).__name__}"
            ):
                custom_ok = False
        report["custom_preserved"] = custom_ok
        if report["converged_before"] and report["converged_after"]:
            diffs: list[float] = []
            for conn_id, values in before["connections"].items():
                var = "E" if "E" in values else "m"
                current = _finite_or_none(
                    getattr(imported.get_conn(conn_id), var).val
                    if hasattr(imported, "get_conn") else None
                )
                if values.get(var) is not None and current is not None:
                    diffs.append(abs(values[var] - current))
            report["max_abs_difference"] = max(diffs) if diffs else None
    except Exception as exc:
        report["status"] = "error"
        report["reason"] = f"{type(exc).__name__}: {exc}"
    return report


__all__ = [
    "BuiltModel",
    "build_network",
    "case_model",
    "export_import_probe",
    "solve_json_model",
    "specification_diagnostics",
]
