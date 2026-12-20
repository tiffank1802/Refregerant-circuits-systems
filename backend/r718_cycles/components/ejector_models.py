"""Protocoles et registre des modèles d'éjecteur sélectionnables.

Chaque modèle implémente le protocole ``EjectorModel`` et s'enregistre dans
``EJECTOR_MODELS`` avec ses métadonnées : identifiant stable, libellé français,
liste de ``ParameterSpec``, hypothèses, limites de validité et statut de
validation honnête (aligné sur ``docs/validation.md``).

Modèle par défaut (index 0) : ``hem_constant_pressure``, qui délègue
directement à ``components/ejector.py`` (``ejector_point`` et
``ejector_sections``) afin de préserver les résultats physiques existants à
l'identique.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from r718_cycles.components.compressor_models import ValidationStatus
from r718_cycles.components.ejector import (
    EjectorPoint,
    EjectorSections,
    ejector_point as _hem_ejector_point,
    ejector_sections as _hem_ejector_sections,
)
from r718_cycles.props import PropertyBackend
from r718_cycles.types import ParameterSpec

DEFAULT_EJECTOR_MODEL_ID = "hem_constant_pressure"


class EjectorModel(Protocol):
    """Interface minimale d'un modèle d'éjecteur 1D au point de conception."""

    id: str

    def validate_params(self, params: Mapping[str, float]) -> str | None:
        """Retourne une raison d'infaisabilité si un paramètre actif est invalide."""
        ...

    def evaluate_point(
        self,
        backend: PropertyBackend,
        h_motive_J_per_kg: float,
        P_motive_Pa: float,
        h_suction_J_per_kg: float,
        P_suction_Pa: float,
        w: float,
        params: Mapping[str, float],
    ) -> EjectorPoint:
        """Calcule le point de fonctionnement 1D pour un taux d'entraînement ``w``."""
        ...

    def size_sections(
        self,
        backend: PropertyBackend,
        point: EjectorPoint,
        m_motive_kg_per_s: float,
        params: Mapping[str, float],
    ) -> EjectorSections:
        """Dimensionne les aires de sections pour le point calculé."""
        ...


@dataclass(frozen=True)
class EjectorModelSpec:
    """Enregistrement d'un modèle d'éjecteur dans le registre."""

    id: str
    index: int
    label_fr: str
    model: EjectorModel
    parameters: tuple[ParameterSpec, ...]
    assumptions: tuple[str, ...]
    validity_limits: tuple[str, ...]
    validation_status: ValidationStatus


class HemConstantPressureEjector:
    """Modèle par défaut : éjecteur 1D HEM à mélange à pression constante (E1)-(E16)."""

    id: str = DEFAULT_EJECTOR_MODEL_ID

    def validate_params(self, params: Mapping[str, float]) -> str | None:
        """Vérifie la présence et les bornes (0, 1] des trois rendements éjecteur."""
        for name in ("eta_nozzle", "eta_mix", "eta_diffuser"):
            if name not in params or params[name] is None:
                return f"missing required parameter: {name}"
            eta = float(params[name])
            if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
                return f"{name} must lie in (0, 1], got {eta!r}"
        return None

    def evaluate_point(
        self,
        backend: PropertyBackend,
        h_motive_J_per_kg: float,
        P_motive_Pa: float,
        h_suction_J_per_kg: float,
        P_suction_Pa: float,
        w: float,
        params: Mapping[str, float],
    ) -> EjectorPoint:
        """Délègue à ``components.ejector.ejector_point`` sans modifier (E1)-(E12)."""
        return _hem_ejector_point(
            backend,
            h_motive_J_per_kg,
            P_motive_Pa,
            h_suction_J_per_kg,
            P_suction_Pa,
            w,
            float(params["eta_nozzle"]),
            float(params["eta_mix"]),
            float(params["eta_diffuser"]),
        )

    def size_sections(
        self,
        backend: PropertyBackend,
        point: EjectorPoint,
        m_motive_kg_per_s: float,
        params: Mapping[str, float],
    ) -> EjectorSections:
        """Délègue à ``components.ejector.ejector_sections`` sans modifier (E13)-(E16)."""
        del params  # inutilisé par le dimensionnement HEM existant
        return _hem_ejector_sections(backend, point, m_motive_kg_per_s)


_HEM_SPEC = EjectorModelSpec(
    id=DEFAULT_EJECTOR_MODEL_ID,
    index=0,
    label_fr="HEM 1D à mélange à pression constante",
    model=HemConstantPressureEjector(),
    parameters=(
        ParameterSpec(
            name="eta_nozzle",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Ejector motive nozzle efficiency. Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_mix",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Ejector mixing efficiency. Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_diffuser",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Ejector diffuser efficiency. Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
    ),
    assumptions=(
        "Équilibre homogène (HEM) dans la tuyère, le mélange et le diffuseur.",
        "Écoulement 1D permanent adiabatique, aspiration au repos (u_s = 0, (E5)).",
        "Mélange complet à pression constante P_s ; sortie du diffuseur à l'arrêt (E12).",
        "Rendements constants (eta_nozzle, eta_mix, eta_diffuser) fournis par l'appelant.",
    ),
    validity_limits=(
        "Condensation et détente flash hors équilibre non modélisées (vitesses ~1000 m/s).",
        "Aucun nombre de Mach calculé en diphasique ; pas de choc explicite.",
        "Pas de modèle de blocage sonique du flux aspiré ni de fonctionnement hors design.",
    ),
    validation_status="non validé",
)

EJECTOR_MODEL_ORDER: tuple[str, ...] = (DEFAULT_EJECTOR_MODEL_ID,)
EJECTOR_MODELS: dict[str, EjectorModelSpec] = {
    _HEM_SPEC.id: _HEM_SPEC,
}


def resolve_ejector_model(
    params: Mapping[str, object],
) -> tuple[EjectorModelSpec | None, str | None]:
    """Résout le modèle d'éjecteur depuis ``params['ejector_model']``.

    En l'absence de ``ejector_model`` (ou si ``None``), renvoie le modèle par
    défaut (index 0). Un entier hors plage ou non entier renvoie
    ``(None, raison)`` pour produire un statut ``infeasible``.
    """
    raw = params.get("ejector_model")
    if raw is None:
        return EJECTOR_MODELS[DEFAULT_EJECTOR_MODEL_ID], None
    if isinstance(raw, bool) or not isinstance(raw, numbers.Real):
        raise TypeError(
            f"parameter 'ejector_model' must be a real number, got {type(raw).__name__}"
        )
    value = float(raw)
    if not math.isfinite(value) or not value.is_integer():
        return None, f"ejector_model must be an integer, got {raw!r}"
    idx = int(value)
    if not (0 <= idx < len(EJECTOR_MODEL_ORDER)):
        return None, (
            f"ejector_model index {idx} out of range "
            f"[0, {len(EJECTOR_MODEL_ORDER) - 1}]"
        )
    return EJECTOR_MODELS[EJECTOR_MODEL_ORDER[idx]], None


def ejector_selector_spec() -> ParameterSpec:
    """Construit la ``ParameterSpec`` du sélecteur entier ``ejector_model``."""
    choices = tuple(EJECTOR_MODELS[mid].label_fr for mid in EJECTOR_MODEL_ORDER)
    return ParameterSpec(
        name="ejector_model",
        unit="count",
        minimum=0.0,
        maximum=float(len(choices) - 1),
        description="Selected ejector model index (0 = HEM 1D constant-pressure mixing).",
        default=0.0,
        choices=choices,
    )


def ejector_model_parameters() -> tuple[ParameterSpec, ...]:
    """Retourne le sélecteur ``ejector_model`` suivi des paramètres des modèles."""
    params: list[ParameterSpec] = [ejector_selector_spec()]
    for mid in EJECTOR_MODEL_ORDER:
        params.extend(EJECTOR_MODELS[mid].parameters)
    return tuple(params)


__all__ = [
    "DEFAULT_EJECTOR_MODEL_ID",
    "EJECTOR_MODELS",
    "EJECTOR_MODEL_ORDER",
    "EjectorModel",
    "EjectorModelSpec",
    "HemConstantPressureEjector",
    "ejector_model_parameters",
    "ejector_selector_spec",
    "resolve_ejector_model",
]
