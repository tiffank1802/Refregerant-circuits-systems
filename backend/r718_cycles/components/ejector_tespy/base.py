"""Classe de base des composants éjecteur TESPy (bilans communs, 2 entrées / 1 sortie).

Un éjecteur mélange deux flux (primaire moteur in1, secondaire aspiré
in2) vers une sortie unique out1, sans échange de chaleur ni de travail
avec l'extérieur. La classe de base TESPy impose des bilans appariés
in_i <-> out_i, faux pour un mélange ; ``Merge`` ajoute l'égalité des
pressions, également fausse ici. ``EjectorBase`` hérite donc de
``NodeBase`` (bilan de masse total) et définit ses propres contraintes
obligatoires : masse totale, énergie adiabatique, et le résidu de
pression du modèle concret (formulation A, décidée par l'expérience de
parité P2a : l'enthalpie de sortie du modèle HEM satisfait déjà le
bilan adiabatique, il ne reste qu'une équation modèle — la pression de
sortie — au-dessus des bilans communs).

Convention TESPy (documentation « Customize Components ») : chaque
équation est une méthode ``*_func`` retournant son résidu en valeurs SI
(``val_SI`` uniquement), accompagnée d'une méthode ``*_dependents``
listant les variables de connexions dont TESPy calcule les dérivées
numériquement. Les valeurs initiales du solveur sont aidées par
``_initial_affine_edges`` (patron ``Merge``) et ``initial_state``.
"""

from __future__ import annotations

import math

from tespy.components.nodes.base import NodeBase
from tespy.tools.data_containers import ComponentParameter, MandatoryConstraint
from tespy.tools.helpers import TESPyComponentError

from r718_cycles.components.ejector_point import EjectorPoint
from r718_cycles.props import CoolPropBackend, PropertyDomainError, backend_for_fluid


class EjectorModelDomainError(TESPyComponentError):
    """Le modèle d'éjecteur est hors domaine aux valeurs courantes du solveur.

    Levée par le résidu de pression lorsque les états courants (y compris
    les itérés intermédiaires du solveur) sont physiquement inacceptables
    pour le modèle : débit primaire non positif, débit secondaire
    négatif, paramètre requis absent, ou réponse du modèle en statut
    différent de ``ok``. Le comportement de TESPy 0.12.4 face à cette
    exception pendant ``Network.solve`` est mesuré par les tests du
    composant (il n'est pas supposé récupérer).
    """


class EjectorBase(NodeBase):
    """Base commune des éjecteurs TESPy : ports fixes et bilans de mélange.

    Rôle :
        Fournir les ports (in1 primaire, in2 secondaire, out1 mélange),
        les bilans communs masse/énergie et le patron du résidu de
        pression du modèle, à spécialiser par sous-classe pour chaque
        modèle d'éjecteur enregistré.

    Entrées (unités) :
        Connexions fluide in1/in2 (SI chez TESPy : kg/s, J/kg, Pa) ;
        paramètres propres à la sous-classe, toujours requis.

    Sorties (unités) :
        Connexion out1 (SI) ; paramètre calculé ``w`` (1, taux
        d'entraînement = débit secondaire / débit primaire).

    Équations :
        Masse totale : m_in1 + m_in2 - m_out = 0 (``NodeBase``) ;
        énergie adiabatique : somme(m_in * h_in) - m_out * h_out = 0 ;
        modèle : p_out - P_out_modèle(in1, in2, w) = 0 (sous-classe).
        Aucune égalité de pression entre ports (contrairement à Merge).

    Hypothèses :
        Écoulement permanent adiabatique sans travail ; fluide unique
        à composition fixée par le réseau (pas de bilan de composition
        variable : le projet ne traite que de l'eau R718 pure) ;
        enthalpies statiques aux ports (les énergies cinétiques sont
        internes au modèle d'éjecteur, pas aux connexions TESPy).

    Limites :
        Le résidu du modèle héberge le modèle maison complet : si les
        itérés du solveur sortent de son domaine, le résidu lève
        ``EjectorModelDomainError`` au lieu d'inventer une valeur.

    Statuts :
        ``TESPyComponentError`` en pré-traitement si un paramètre requis
        n'est pas spécifié ; ``EjectorModelDomainError`` si le modèle
        est hors domaine aux valeurs courantes. La réévaluation finale
        par ``model_at_solution`` ne retourne un point que si le modèle
        répond ``ok`` à la solution convergée.

    Références :
        Documentation TESPy 0.12.4, « Customize Components » ;
        ``docs/ejector_model.md`` pour les équations (E1)-(E16) des
        modèles concrets.
    """

    model_id: str = ""
    _REQUIRED_PARAMS: tuple[str, ...] = ()

    @staticmethod
    def inlets() -> list[str]:
        """Ports d'entrée fixes : in1 primaire (moteur), in2 secondaire (aspiré)."""
        return ["in1", "in2"]

    @staticmethod
    def outlets() -> list[str]:
        """Port de sortie fixe : out1, le mélange après diffuseur."""
        return ["out1"]

    @staticmethod
    def port_descriptions() -> dict[str, str]:
        """Rôles des ports pour l'interface (zone Model)."""
        return {
            "in1": "primaire (moteur)",
            "in2": "secondaire (aspiré)",
            "out1": "mélange (sortie diffuseur)",
        }

    def initial_state(self, port: str) -> dict[str, str] | None:
        """Phases attendues aux ports, pour les valeurs initiales du solveur.

        Le port moteur suit l'état moteur réel de la connexion in1
        (``_motive_phase_hint``) : liquide pour les réseaux à moteur
        liquide, gaz pour les réseaux à moteur vapeur — l'historique
        « liquide » fixe ne vaut que comme repli quand l'état n'est pas
        encore lisible à cet appel.
        """
        if port == "in1":
            return {"phase": self._motive_phase_hint()}
        if port == "in2":
            return {"phase": "gas"}
        if port == "out1":
            return {"phase": "two-phase"}
        return None

    def _ejector_backend(self) -> CoolPropBackend:
        """Backend sur le fluide commun des deux entrées (jamais un défaut).

        Lit la composition des connexions in1/in2 : une entrée sans
        fluide lisible, deux fluides différents (après canonisation des
        alias) ou un mélange à plus d'un constituant lève
        ``EjectorModelDomainError`` — jamais l'eau par défaut.
        """
        fluids: list[str] = []
        for index, conn in enumerate(self.inl):
            composition = conn.fluid.val
            names = [name for name, value in composition.items() if value]
            if len(names) != 1:
                raise EjectorModelDomainError(
                    f"ejector fluid: inlet {index + 1} must carry exactly one "
                    f"pure fluid, got {composition!r}"
                )
            try:
                backend = backend_for_fluid(names[0])
            except PropertyDomainError as exc:
                raise EjectorModelDomainError(
                    f"ejector fluid: unknown fluid {names[0]!r} at inlet {index + 1}"
                ) from exc
            fluids.append(backend.fluid)
        if fluids[0] != fluids[1]:
            raise EjectorModelDomainError(
                f"ejector fluid mismatch: primary {fluids[0]!r} vs "
                f"secondary {fluids[1]!r}; both inlets must carry the same fluid"
            )
        return backend_for_fluid(fluids[0])

    def _motive_phase_hint(self) -> str:
        """Classe la phase de l'état moteur réel raccordé à in1.

        Ordre de lecture sur la connexion primaire : titre imposé
        (``x`` spécifié), comparaison température/pression à la
        saturation, puis enthalpie à pression donnée face aux
        enthalpies saturées. Tout échec de lecture (variable non
        fixée, valeur non finie, hors domaine) retombe sur le repli
        historique « liquide ». Ce n'est qu'une amorce du solveur :
        seuls les bilans et le résidu du modèle font foi ensuite.
        """
        conn = self.inl[0]
        try:
            x_val = conn.x.val_SI
            if x_val is not None and math.isfinite(x_val):
                if x_val <= 0.0:
                    return "liquid"
                if x_val >= 1.0:
                    return "gas"
                return "two-phase"
            t_val = conn.T.val_SI
            p_val = conn.p.val_SI
            if (
                t_val is not None
                and p_val is not None
                and math.isfinite(t_val)
                and math.isfinite(p_val)
                and float(p_val) > 0.0
            ):
                backend = self._ejector_backend()
                t_sat = backend.saturation_temperature(float(p_val))
                if float(t_val) < t_sat:
                    return "liquid"
                if float(t_val) > t_sat:
                    return "gas"
                return "two-phase"
            h_val = conn.h.val_SI
            if (
                p_val is not None
                and h_val is not None
                and math.isfinite(p_val)
                and math.isfinite(h_val)
                and float(p_val) > 0.0
            ):
                backend = self._ejector_backend()
                h_f = backend.h("P", float(p_val), "Q", 0.0)
                h_g = backend.h("P", float(p_val), "Q", 1.0)
                if float(h_val) <= h_f:
                    return "liquid"
                if float(h_val) >= h_g:
                    return "gas"
                return "two-phase"
        except Exception:  # l'amorce ne doit jamais faire échouer le pré-traitement
            pass
        return "liquid"

    def _initial_affine_edges(self) -> list[tuple]:
        # Patron Merge : pressions et enthalpies des entrées vers la sortie
        # comme valeurs initiales approchées (poids faible sur h) ; ce ne sont
        # que des amorces, les équations du modèle font le reste.
        outlet = self.outl[0]
        edges: list[tuple] = []
        for conn in self.inl:
            edges += [(conn.p, outlet.p, 1.0, 0.0), (conn.h, outlet.h, 1.0, 0.0, 0.04)]
        return edges

    def get_parameters(self) -> dict:
        """Paramètres communs : ``w`` calculé en post-traitement (pattern A)."""
        params = super().get_parameters()
        params["w"] = ComponentParameter(
            description="Entrainment ratio m_secondary/m_primary (calculated).",
            quantity="ratio",
            calc=self._calc_w,
        )
        return params

    def _calc_w(self) -> float | None:
        """Taux d'entraînement aux valeurs courantes (variables solveur)."""
        m_primary = self.inl[0].m.val_SI
        m_secondary = self.inl[1].m.val_SI
        if m_primary is None or m_secondary is None or m_primary == 0:
            return None
        return m_secondary / m_primary

    def _preprocess(self, row_idx: int) -> int:
        """Exige les paramètres du modèle avant résolution (patron du tutoriel)."""
        for name in self._REQUIRED_PARAMS:
            if not getattr(self, name).is_set:
                raise TESPyComponentError(
                    f"The component {self.label} of type "
                    f"{self.__class__.__name__} requires parameter {name} to be "
                    "specified."
                )
        return super()._preprocess(row_idx)

    def get_mandatory_constraints(self) -> dict:
        """Contraintes obligatoires : masse totale, énergie, pression du modèle."""
        return {
            "mass_flow_constraints": MandatoryConstraint(
                func=self.mass_flow_func,
                dependents=self.mass_flow_dependents,
                num_eq_sets=1,
                description="total mass balance constraint",
            ),
            "energy_balance_constraints": MandatoryConstraint(
                func=self.energy_balance_func,
                dependents=self.energy_balance_dependents,
                num_eq_sets=1,
                infer_composition=False,
                description="adiabatic energy balance constraint",
            ),
            "model_pressure_constraints": MandatoryConstraint(
                func=self.model_pressure_func,
                dependents=self.model_pressure_dependents,
                num_eq_sets=1,
                description="ejector model outlet pressure constraint",
            ),
        }

    def energy_balance_func(self) -> float:
        """Résidu du bilan d'énergie adiabatique : entrées = sortie (SI)."""
        primary, secondary, outlet = self.inl[0], self.inl[1], self.outl[0]
        return (
            primary.m.val_SI * primary.h.val_SI
            + secondary.m.val_SI * secondary.h.val_SI
            - outlet.m.val_SI * outlet.h.val_SI
        )

    def energy_balance_dependents(self) -> list:
        """Variables du bilan d'énergie : débits et enthalpies des trois ports."""
        return [c.m for c in self.inl + self.outl] + [c.h for c in self.inl + self.outl]

    def _model_params(self) -> dict[str, float]:
        """Paramètres du modèle aux valeurs SI courantes (sous-classe)."""
        raise NotImplementedError

    def _evaluate_model_at_current_values(self) -> EjectorPoint:
        """Évalue le modèle d'éjecteur aux ``val_SI`` courants des connexions.

        Lève ``EjectorModelDomainError`` si les débits courants sont
        inacceptables ou si le modèle répond autre chose que ``ok`` :
        jamais de pression de sortie fabriquée.
        """
        primary, secondary = self.inl[0], self.inl[1]
        m_primary = primary.m.val_SI
        m_secondary = secondary.m.val_SI
        if m_primary is None or m_secondary is None or m_primary <= 0 or m_secondary < 0:
            raise EjectorModelDomainError(
                f"ejector model domain: unacceptable mass flows at current "
                f"values (m_primary={m_primary!r}, m_secondary={m_secondary!r})"
            )
        point = self._MODEL.evaluate_point(
            self._ejector_backend(),
            primary.h.val_SI,
            primary.p.val_SI,
            secondary.h.val_SI,
            secondary.p.val_SI,
            m_secondary / m_primary,
            self._model_params(),
        )
        if point.status != "ok" or point.P_out_Pa is None:
            raise EjectorModelDomainError(
                f"ejector model {point.status}: {point.reason}"
            )
        return point

    def model_pressure_func(self) -> float:
        """Résidu de pression du modèle : p_out - P_out_modèle (Pa)."""
        point = self._evaluate_model_at_current_values()
        return self.outl[0].p.val_SI - point.P_out_Pa

    def model_pressure_dependents(self) -> list:
        """Variables du résidu de pression : états d'entrée et p_out."""
        primary, secondary = self.inl[0], self.inl[1]
        return [
            primary.m,
            secondary.m,
            primary.h,
            secondary.h,
            primary.p,
            secondary.p,
            self.outl[0].p,
        ]

    def model_at_solution(self) -> EjectorPoint:
        """Réévalue le modèle aux valeurs convergées (critère d'acceptation).

        À appeler après une résolution réussie : ne retourne un point
        que si le modèle répond ``ok`` à la solution ; sinon lève
        ``EjectorModelDomainError`` — la solution TESPy ne doit jamais
        être présentée comme valide si le modèle la désavoue.
        """
        return self._evaluate_model_at_current_values()
