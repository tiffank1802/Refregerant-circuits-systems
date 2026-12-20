"""Cœur physique des cycles frigorifiques à l'eau (R718).

Sous-modules : ``props`` (backend de propriétés), ``types`` (contrat
Conditions/Result), ``components`` (modèles de composants purs), ``cycles``
(topologies et registre ``TOPOLOGIES``), ``criteria``, ``sweeps`` et
``optimization``. Les noms de premier niveau sont importés paresseusement
(``__getattr__``) pour éviter les cycles d'import entre le paquet et ses
sous-modules.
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
