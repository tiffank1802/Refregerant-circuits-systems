"""Spécifications de paramètres pour les modèles d'éjecteur TESPy sélectionnables.

Fournit les ``ParameterSpec`` du sélecteur d'éjecteur sur ``ejector_expansion``
(HEM 1D TESPy à pression constante par défaut + Elbel 0D TESPy ``Elbel0DEjector``,
tous deux résolus dans le réseau C1 V1) ainsi que la
``CycleSpec`` complète du cycle ``c1_return_pump_tespy`` (précompression C1
TESPy V2 avec repompage liquide vers le condenseur).
"""

from __future__ import annotations

from r718_cycles.components.compressor_models import compressor_model_parameters
from r718_cycles.cycles.c1_return_pump_tespy import (
    TOPOLOGY_ID as _C1_TESPY_ID,
    c1_return_pump_tespy_parameters,
    run_c1_return_pump_tespy_cycle,
)
from r718_cycles.types import ParameterSpec

EJECTOR_EXPANSION_EJECTOR_LABELS: tuple[str, ...] = (
    "HEM 1D TESPy (pression constante)",
    "Elbel 0D TESPy (Elbel0DEjector)",
)


def ejector_expansion_ejector_parameters() -> tuple[ParameterSpec, ...]:
    """Déclare le sélecteur ``ejector_model`` et ses paramètres pour ``ejector_expansion``.

    Rôle :
    À utiliser dans ``cycles/__init__.py`` pour exposer à la fois le modèle
    HEM 1D TESPy par défaut (``ejector_model = 0``) et le composant TESPy
    ``Elbel0DEjector`` (``ejector_model = 1``), avec marquage explicite des
    paramètres actifs/inactifs via ``depends_on`` et ``active_values``.

    Entrées (unités) :
    Aucune.

    Sorties (unités) :
    Tuple de ``ParameterSpec`` (``ejector_model``, ``eta_nozzle``,
    ``eta_mix``, ``eta_diffuser``, ``eta_elbel``).

    Équations :
    Aucune : métadonnées déclaratives du contrat.

    Hypothèses :
    Le choix par défaut ``ejector_model = 0`` correspond au modèle HEM 1D
    historique (mêmes équations, composant TESPy adossé au modèle maison).

    Limites :
    Aucune valeur numérique par défaut pour les rendements requis (``None``).

    Statuts :
    Aucun : construction déterministe.

    Références :
    ``cycles/ejector_expansion.py`` ; ``cycles/_ejector_expansion_elbel.py``.
    """
    return (
        ParameterSpec(
            name="ejector_model",
            unit="count",
            minimum=0.0,
            maximum=float(len(EJECTOR_EXPANSION_EJECTOR_LABELS) - 1),
            description=(
                "Selected ejector component index "
                "(0 = HEM 1D TESPy pression constante, 1 = Elbel 0D TESPy Elbel0DEjector)."
            ),
            default=0.0,
            choices=EJECTOR_EXPANSION_EJECTOR_LABELS,
        ),
        ParameterSpec(
            name="eta_nozzle",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description=(
                "Nozzle isentropic efficiency in (0, 1] "
                "(active for ejector_model = 0). Required. # TODO: verify source"
            ),
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_mix",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description=(
                "Mixing efficiency in (0, 1] "
                "(active for ejector_model = 0). Required. # TODO: verify source"
            ),
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_diffuser",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description=(
                "Diffuser efficiency in (0, 1] "
                "(active for ejector_model = 0). Required. # TODO: verify source"
            ),
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_elbel",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description=(
                "Elbel 0D ejector efficiency in [0, 1] "
                "(active for ejector_model = 1). Required. # TODO: verify source"
            ),
            default=None,
            depends_on="ejector_model",
            active_values=(1,),
        ),
    )


__all__ = [
    "EJECTOR_EXPANSION_EJECTOR_LABELS",
    "_C1_TESPY_ID",
    "c1_return_pump_tespy_parameters",
    "compressor_model_parameters",
    "ejector_expansion_ejector_parameters",
    "run_c1_return_pump_tespy_cycle",
]
