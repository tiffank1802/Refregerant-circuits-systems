"""Éjecteur TESPy du modèle HEM 1D à pression constante (formulation A).

Sous-classe de ``EjectorBase`` qui branche le modèle maison
``hem_constant_pressure`` (équilibre homogène, mélange à pression
constante, équations (E1)-(E12) de ``docs/ejector_model.md``) comme
unique équation modèle : le résidu de pression hérité compare la
pression de sortie du réseau à ``P_out`` calculée par le modèle aux
états d'entrée courants et au taux d'entraînement courant
``w = m_in2 / m_in1``. Le comportement de ``P_out(w)`` (strictement
décroissante, domaine contigu) est vérifié par les tests du composant
sur la plage du projet, ce qui rend aussi le problème inverse
(pression de sortie imposée, débit aspiré libre) bien posé.
"""

from __future__ import annotations

from tespy.components.component import component_registry
from tespy.tools.data_containers import ComponentParameter, MandatoryConstraint

from r718_cycles.components.ejector_models import DEFAULT_EJECTOR_MODEL_ID
from r718_cycles.components.ejector_models import HemConstantPressureEjector as _HemModel
from r718_cycles.components.ejector_tespy.base import EjectorBase


@component_registry
class HemConstantPressureEjector(EjectorBase):
    """Éjecteur TESPy du modèle HEM à pression constante.

    Rôle :
        Résoudre le point de l'éjecteur HEM par le solveur TESPy :
        bilans communs hérités, plus le résidu de pression du modèle
        HEM aux états courants des connexions.

    Entrées (unités) :
        in1 primaire et in2 secondaire (SI, via les connexions) ;
        ``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` (1, requis,
        dans [0, 1], sans défaut — fixtures des tests marquées
        ``# TODO: verify source`` côté appelant).

    Sorties (unités) :
        out1 mélange (SI) ; paramètre ``w`` calculé (1) ;
        ``model_at_solution()`` retourne le ``EjectorPoint`` du modèle
        réévalué à la solution (états internes inclus).

    Équations :
        Communes : masse totale et énergie adiabatique (base).
        Modèle : p_out - P_out_HEM(in1, in2, w) = 0, avec P_out_HEM
        issu de (E1)-(E12) via ``HemConstantPressureEjector.evaluate_point``.

    Hypothèses :
        Celles du modèle HEM (constantes dans son registre) : HEM,
        écoulement 1D permanent adiabatique, aspiration au repos,
        mélange à pression constante, sortie diffuseur à l'arrêt,
        rendements constants fournis par l'appelant.

    Limites :
        Hérite des limites du modèle HEM (pas de choc ni de blocage
        sonique explicites) ; validation « non validé » inchangée.

    Statuts :
        Paramètre requis absent : ``TESPyComponentError`` en
        pré-traitement ; modèle hors domaine aux valeurs courantes
        (itérés ou solution) : ``EjectorModelDomainError``.

    Références :
        ``docs/ejector_model.md`` (E1)-(E12) ;
        ``components/ejector_models.py`` (registre du modèle) ;
        ``docs/RECOMMANDATION_TESPY.md`` (étape du composant éjecteur).
    """

    model_id: str = DEFAULT_EJECTOR_MODEL_ID
    _MODEL = _HemModel()
    _REQUIRED_PARAMS: tuple[str, ...] = ("eta_nozzle", "eta_mix", "eta_diffuser")
    _ETA_DESCRIPTIONS: dict[str, str] = {
        "eta_nozzle": "Ejector motive nozzle efficiency. Required. # TODO: verify source",
        "eta_mix": "Ejector mixing efficiency. Required. # TODO: verify source",
        "eta_diffuser": "Ejector diffuser efficiency. Required. # TODO: verify source",
    }

    def get_parameters(self) -> dict:
        """Ajoute les trois rendements HEM, requis et bornés dans [0, 1]."""
        params = super().get_parameters()
        for name in self._REQUIRED_PARAMS:
            params[name] = ComponentParameter(
                description=self._ETA_DESCRIPTIONS[name],
                min_val=0.0,
                max_val=1.0,
                quantity="efficiency",
            )
        return params

    def get_mandatory_constraints(self) -> dict:
        """Contraintes héritées, le résidu modèle déclarant ses paramètres.

        TESPy 0.12.4 ne rend un paramètre réglable par ``set_attr`` que
        s'il porte sa propre équation ou s'il est consommé : déclaré
        dans ``elements`` d'une contrainte obligatoire, le paramètre
        est marqué consommé à l'initialisation du composant. Nos
        rendements n'ont pas d'équation propre (ils lisent le résidu
        de pression), ils sont donc déclarés ici.
        """
        constraints = super().get_mandatory_constraints()
        constraints["model_pressure_constraints"] = MandatoryConstraint(
            func=self.model_pressure_func,
            dependents=self.model_pressure_dependents,
            num_eq_sets=1,
            elements=list(self._REQUIRED_PARAMS),
            description="ejector model outlet pressure constraint",
        )
        return constraints

    def _model_params(self) -> dict[str, float]:
        """Rendements aux valeurs SI courantes, pour ``evaluate_point``."""
        return {name: float(getattr(self, name).val_SI) for name in self._REQUIRED_PARAMS}
