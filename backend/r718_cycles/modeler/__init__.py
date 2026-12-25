"""Modélisateur graphique TESPy générique (pré-traitement/solveur/post-traitement).

Catalogue de composants par introspection (``catalog``), validation
structurelle pilotée par le catalogue (``validation``), modèle JSON
(composants, connexions, spécifications, positions) construit et
résolu en réseau TESPy (``json_model``), cas de référence en données
JSON (``cases/``). L'API minimale du modélisateur est servie par
``api.routes_modeler`` ; la proposition d'architecture et les jalons
sont dans ``docs/modeler_spike.md``.
"""

from r718_cycles.modeler.catalog import discover_component_classes, generate_catalog
from r718_cycles.modeler.json_model import (
    build_network,
    case_model,
    export_import_probe,
    solve_json_model,
    specification_diagnostics,
)
from r718_cycles.modeler.validation import LIMITS, validate_model

__all__ = [
    "LIMITS",
    "build_network",
    "case_model",
    "discover_component_classes",
    "export_import_probe",
    "generate_catalog",
    "solve_json_model",
    "specification_diagnostics",
    "validate_model",
]
