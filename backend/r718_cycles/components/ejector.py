"""Ejector component facade: point computation + section sizing.

The computation lives in ``ejector_point.py`` and the sizing in
``ejector_sections.py``; this module re-exports both so the public import
paths (``r718_cycles.components.ejector``) are preserved.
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
