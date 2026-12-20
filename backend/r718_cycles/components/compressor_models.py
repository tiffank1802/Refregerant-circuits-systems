"""Protocoles et registre des modèles de compresseur sélectionnables.

Chaque modèle implémente le protocole ``CompressorModel`` et s'enregistre dans
``COMPRESSOR_MODELS`` avec ses métadonnées : identifiant stable, libellé
français, liste de ``ParameterSpec``, hypothèses, limites de validité et
statut de validation honnête (aligné sur ``docs/validation.md``).

Modèle par défaut (index 0) : ``constant_isentropic_efficiency``, qui délègue
directement à ``components/compressor.py::compress`` afin de préserver les
résultats physiques existants à l'identique.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from r718_cycles.components.compressor import compress as _compress_constant_eta
from r718_cycles.props import FluidState, PropertyBackend
from r718_cycles.types import ParameterSpec

ValidationStatus = Literal[
    "vérifié par invariant",
    "vérifié par calcul à la main (tables de vapeur)",
    "non validé",
]

DEFAULT_COMPRESSOR_MODEL_ID = "constant_isentropic_efficiency"


class CompressorModel(Protocol):
    """Interface minimale d'un modèle de compression adiabatique d'étage."""

    id: str

    def validate_params(self, params: Mapping[str, float]) -> str | None:
        """Retourne une raison d'infaisabilité si un paramètre actif est invalide."""
        ...

    def compress(
        self,
        backend: PropertyBackend,
        suction: FluidState,
        discharge_pressure_Pa: float,
        params: Mapping[str, float],
    ) -> FluidState:
        """Calcule l'état de refoulement à ``discharge_pressure_Pa``."""
        ...


@dataclass(frozen=True)
class CompressorModelSpec:
    """Enregistrement d'un modèle de compresseur dans le registre."""

    id: str
    index: int
    label_fr: str
    model: CompressorModel
    parameters: tuple[ParameterSpec, ...]
    assumptions: tuple[str, ...]
    validity_limits: tuple[str, ...]
    validation_status: ValidationStatus


class ConstantIsentropicCompressor:
    """Modèle par défaut : rendement isentropique constant ``eta_is``."""

    id: str = DEFAULT_COMPRESSOR_MODEL_ID

    def validate_params(self, params: Mapping[str, float]) -> str | None:
        """Vérifie la présence et les bornes (0, 1] de ``eta_is``."""
        if "eta_is" not in params or params["eta_is"] is None:
            return "missing required parameter: eta_is"
        eta_is = float(params["eta_is"])
        if not math.isfinite(eta_is) or not (0.0 < eta_is <= 1.0):
            return f"eta_is must lie in (0, 1], got {eta_is!r}"
        return None

    def compress(
        self,
        backend: PropertyBackend,
        suction: FluidState,
        discharge_pressure_Pa: float,
        params: Mapping[str, float],
    ) -> FluidState:
        """Délègue à ``components.compressor.compress`` sans modifier les équations."""
        return _compress_constant_eta(
            backend, suction, discharge_pressure_Pa, float(params["eta_is"])
        )


_CONSTANT_ETA_SPEC = CompressorModelSpec(
    id=DEFAULT_COMPRESSOR_MODEL_ID,
    index=0,
    label_fr="Rendement isentropique constant",
    model=ConstantIsentropicCompressor(),
    parameters=(
        ParameterSpec(
            name="eta_is",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description=(
                "Compressor constant isentropic efficiency. Required. "
                "# TODO: verify source"
            ),
            default=None,
            depends_on="compressor_model",
            active_values=(0,),
        ),
    ),
    assumptions=(
        "Écoulement permanent et adiabatique (aucune perte thermique vers l'extérieur).",
        "Énergies cinétique et potentielle négligées dans le composant.",
        "Rendement isentropique constant eta_is fourni par l'appelant (sans défaut).",
        "Aucune perte de pression interne aux brides d'aspiration et de refoulement.",
    ),
    validity_limits=(
        "Rendement constant indépendant du point de fonctionnement (pas de carte compresseur).",
        "Aucun couplage géométrie/vitesse périphérique/performance (voir ROADMAP D1).",
        "Compression diphasique non modélisée en entrée.",
    ),
    validation_status="non validé",
)

COMPRESSOR_MODEL_ORDER: tuple[str, ...] = (DEFAULT_COMPRESSOR_MODEL_ID,)
COMPRESSOR_MODELS: dict[str, CompressorModelSpec] = {
    _CONSTANT_ETA_SPEC.id: _CONSTANT_ETA_SPEC,
}


def resolve_compressor_model(
    params: Mapping[str, object],
) -> tuple[CompressorModelSpec | None, str | None]:
    """Résout le modèle de compresseur depuis ``params['compressor_model']``.

    En l'absence de ``compressor_model`` (ou si ``None``), renvoie le modèle
    par défaut (index 0). Un entier hors plage ou non entier renvoie
    ``(None, raison)`` pour produire un statut ``infeasible``.
    """
    raw = params.get("compressor_model")
    if raw is None:
        return COMPRESSOR_MODELS[DEFAULT_COMPRESSOR_MODEL_ID], None
    if isinstance(raw, bool) or not isinstance(raw, numbers.Real):
        raise TypeError(
            f"parameter 'compressor_model' must be a real number, got {type(raw).__name__}"
        )
    value = float(raw)
    if not math.isfinite(value) or not value.is_integer():
        return None, f"compressor_model must be an integer, got {raw!r}"
    idx = int(value)
    if not (0 <= idx < len(COMPRESSOR_MODEL_ORDER)):
        return None, (
            f"compressor_model index {idx} out of range "
            f"[0, {len(COMPRESSOR_MODEL_ORDER) - 1}]"
        )
    return COMPRESSOR_MODELS[COMPRESSOR_MODEL_ORDER[idx]], None


def compressor_selector_spec() -> ParameterSpec:
    """Construit la ``ParameterSpec`` du sélecteur entier ``compressor_model``."""
    choices = tuple(COMPRESSOR_MODELS[mid].label_fr for mid in COMPRESSOR_MODEL_ORDER)
    return ParameterSpec(
        name="compressor_model",
        unit="count",
        minimum=0.0,
        maximum=float(len(choices) - 1),
        description="Selected compressor model index (0 = constant isentropic efficiency).",
        default=0.0,
        choices=choices,
    )


def compressor_model_parameters() -> tuple[ParameterSpec, ...]:
    """Retourne le sélecteur ``compressor_model`` suivi des paramètres des modèles."""
    params: list[ParameterSpec] = [compressor_selector_spec()]
    for mid in COMPRESSOR_MODEL_ORDER:
        params.extend(COMPRESSOR_MODELS[mid].parameters)
    return tuple(params)


__all__ = [
    "COMPRESSOR_MODELS",
    "COMPRESSOR_MODEL_ORDER",
    "CompressorModel",
    "CompressorModelSpec",
    "ConstantIsentropicCompressor",
    "DEFAULT_COMPRESSOR_MODEL_ID",
    "ValidationStatus",
    "compressor_model_parameters",
    "compressor_selector_spec",
    "resolve_compressor_model",
]
