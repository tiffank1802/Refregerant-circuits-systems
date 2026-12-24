"""Registre des composants éjecteur TESPy, indexé par ``model_id`` du modèle maison.

Le constructeur d'un cycle TESPy choisit la classe de composant par
l'identifiant stable du modèle d'éjecteur (même sélecteur que le
contrat, ``ejector_model``), puis impose ses paramètres par
``set_attr``. Ajouter un modèle au registre maison puis une
sous-classe ici ne requiert aucune modification des cycles déjà
portés (règle n°7 étendue aux composants TESPy).
"""

from __future__ import annotations

from r718_cycles.components.ejector_tespy.base import EjectorBase
from r718_cycles.components.ejector_tespy.hem_constant_pressure import (
    HemConstantPressureEjector,
)

TESPY_EJECTOR_COMPONENTS: dict[str, type[EjectorBase]] = {
    HemConstantPressureEjector.model_id: HemConstantPressureEjector,
}

DEFAULT_TESPY_EJECTOR_MODEL_ID: str = HemConstantPressureEjector.model_id


def get_tespy_ejector_component(model_id: str | None = None) -> type[EjectorBase]:
    """Retourne la classe de composant TESPy pour ``model_id``.

    Rôle :
        Résoudre la classe de composant éjecteur TESPy correspondant
        à un identifiant de modèle du registre maison.

    Entrées (unités) :
        ``model_id`` (str ou None) ; None désigne le modèle par défaut.

    Sorties (unités) :
        La classe de composant (sous-classe de ``EjectorBase``), à
        instancier avec un label puis à paramétrer par ``set_attr``.

    Équations :
        Aucune : simple recherche dans le registre local.

    Hypothèses :
        Les identifiants sont ceux de ``components/ejector_models.py`` ;
        un identifiant inconnu n'est jamais remplacé silencieusement.

    Limites :
        Ne couvre que les modèles déjà portés en composant TESPy ;
        les autres modèles du registre maison restent utilisables
        uniquement par le solveur maison.

    Statuts :
        Lève ``KeyError`` si ``model_id`` n'est pas enregistré ici.

    Références :
        ``components/ejector_models.py`` (registre des modèles).
    """
    resolved_id = DEFAULT_TESPY_EJECTOR_MODEL_ID if model_id is None else model_id
    try:
        return TESPY_EJECTOR_COMPONENTS[resolved_id]
    except KeyError:
        available = ", ".join(sorted(TESPY_EJECTOR_COMPONENTS))
        raise KeyError(
            f"unknown TESPy ejector component {resolved_id!r} (available: {available})"
        ) from None
