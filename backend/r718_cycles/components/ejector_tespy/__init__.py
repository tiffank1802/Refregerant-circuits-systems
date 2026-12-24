"""Composants éjecteur TESPy : modèles d'éjecteur enregistrés comme composants.

Ce paquet transforme chaque modèle d'éjecteur du registre maison
(``components/ejector_models.py``) en un composant TESPy personnalisé
(sous-classe de la classe de base ``EjectorBase``), afin que le solveur
TESPy résolve le point de l'éjecteur par ses équations résiduelles
mêmes, au lieu d'un appel externe après résolution.

Rôle :
    Point d'entrée du paquet des composants éjecteur TESPy.

Entrées (unités) :
    Aucune entrée directe ; voir chaque classe et le registre.

Sorties (unités) :
    Aucune sortie directe ; voir chaque classe et le registre.

Équations :
    Définies par chaque sous-classe de modèle (voir ``base.py`` pour
    les bilans communs et le résidu de pression du modèle).

Hypothèses :
    TESPy est le seul moteur de résolution ; les équations des
    composants ne lisent que les valeurs SI (``val_SI``) des connexions
    et des paramètres, conformément à la documentation TESPy.

Limites :
    Fluide unique (composition fixée par le réseau) ; voir ``base.py``.

Statuts :
    Voir chaque classe ; un modèle hors domaine pendant les itérations
    lève ``EjectorModelDomainError`` (comportement TESPy 0.12.4 mesuré
    par les tests du composant).

Références :
    Documentation TESPy, « Customize Components » et tutoriel
    « How to develop a new component » (version 0.12.4 épinglée).
"""

from r718_cycles.components.ejector_tespy.base import EjectorBase
from r718_cycles.components.ejector_tespy.base import EjectorModelDomainError
from r718_cycles.components.ejector_tespy.hem_constant_pressure import (
    HemConstantPressureEjector,
)
from r718_cycles.components.ejector_tespy.registry import TESPY_EJECTOR_COMPONENTS
from r718_cycles.components.ejector_tespy.registry import get_tespy_ejector_component

__all__ = [
    "TESPY_EJECTOR_COMPONENTS",
    "EjectorBase",
    "EjectorModelDomainError",
    "HemConstantPressureEjector",
    "get_tespy_ejector_component",
]
