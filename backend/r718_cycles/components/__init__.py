"""Composants réutilisables des cycles (fonctions pures ; voir la docstring de chaque module).

Ce module réexporte les modèles de compresseur et d'éjecteur pour les
importer depuis un seul endroit ; il ne définit aucun calcul propre.
"""

from r718_cycles.components.compressor import compress, specific_work_J_per_kg
from r718_cycles.components.compressor_models import (
    COMPRESSOR_MODELS,
    COMPRESSOR_MODEL_ORDER,
    CompressorModel,
    CompressorModelSpec,
    ConstantIsentropicCompressor,
    DEFAULT_COMPRESSOR_MODEL_ID,
    resolve_compressor_model,
)
from r718_cycles.components.ejector import (
    HEM_WARNING,
    EjectorPoint,
    EjectorSections,
    ejector_point,
    ejector_sections,
)
from r718_cycles.components.ejector_models import (
    DEFAULT_EJECTOR_MODEL_ID,
    EJECTOR_MODELS,
    EJECTOR_MODEL_ORDER,
    EjectorModel,
    EjectorModelSpec,
    HemConstantPressureEjector,
    resolve_ejector_model,
)

__all__ = [
    "COMPRESSOR_MODELS",
    "COMPRESSOR_MODEL_ORDER",
    "CompressorModel",
    "CompressorModelSpec",
    "ConstantIsentropicCompressor",
    "DEFAULT_COMPRESSOR_MODEL_ID",
    "DEFAULT_EJECTOR_MODEL_ID",
    "EJECTOR_MODELS",
    "EJECTOR_MODEL_ORDER",
    "EjectorModel",
    "EjectorModelSpec",
    "EjectorPoint",
    "EjectorSections",
    "HEM_WARNING",
    "HemConstantPressureEjector",
    "compress",
    "ejector_point",
    "ejector_sections",
    "resolve_compressor_model",
    "resolve_ejector_model",
    "specific_work_J_per_kg",
]
