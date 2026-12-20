"""Façade du composant éjecteur : réexporte le point et les sections.

Le calcul du point de fonctionnement vit dans ``ejector_point.py`` et le
dimensionnement des sections dans ``ejector_sections.py`` (E1)-(E16) de
docs/ejector_model.md. Ce module ne fait que réexporter les noms publics
pour préserver les chemins d'import existants.
"""

from __future__ import annotations

from r718_cycles.components.ejector_point import HEM_WARNING, EjectorPoint, ejector_point
from r718_cycles.components.ejector_sections import EjectorSections, ejector_sections

__all__ = [
    "HEM_WARNING",
    "EjectorPoint",
    "EjectorSections",
    "ejector_point",
    "ejector_sections",
]
