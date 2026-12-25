"""Spike de modélisateur graphique TESPy générique (hors API et frontend).

Faisabilité uniquement : catalogue de composants par introspection
(``catalog``), modèle JSON (composants, connexions, spécifications,
équations utilisateur, positions) construit et résolu en réseau
TESPy (``json_model``), cas de référence en données JSON
(``cases/``). Aucun branchement au registre ``TOPOLOGIES``, à l'API
ou au frontend ; les propositions d'architecture et de jalons sont
dans ``docs/modeler_spike.md``.
"""

from r718_cycles.modeler.catalog import discover_component_classes, generate_catalog
from r718_cycles.modeler.json_model import (
    build_network,
    case_model,
    export_import_probe,
    solve_json_model,
    specification_diagnostics,
)

__all__ = [
    "build_network",
    "case_model",
    "discover_component_classes",
    "export_import_probe",
    "generate_catalog",
    "solve_json_model",
    "specification_diagnostics",
]
