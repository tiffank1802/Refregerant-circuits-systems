"""Water (R718) refrigeration cycle physics core.

Submodules: ``props`` (property backend), ``types`` (Conditions/Result
contract), ``components`` (pure component models), ``cycles`` (topologies
and the ``TOPOLOGIES`` registry). Top-level names are imported lazily to
avoid import cycles between the package and its submodules.
"""

from __future__ import annotations

from typing import Any

__version__ = "0.1.0"

_LAZY = {
    "Conditions": "r718_cycles.types",
    "Result": "r718_cycles.types",
    "StatePoint": "r718_cycles.types",
    "TOPOLOGIES": "r718_cycles.cycles",
}


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        import importlib

        return getattr(importlib.import_module(_LAZY[name]), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["Conditions", "Result", "StatePoint", "TOPOLOGIES", "__version__"]
