"""Éjecteur TESPy 0D « Elbel » : rendement unique imposé, pression de sortie résolue.

Sous-classe de ``EjectorBase`` qui remplace le modèle HEM par la
corrélation 0D d'Elbel : un seul paramètre ``eta`` relie le travail
isentrope de compression du secondaire au travail isentrope disponible
du primaire. L'équation est écrite en forme produit (sans division par
``h_m - h(p_d, s_m)``, qui peut s'annuler) et ferme la pression de
sortie ``p_out`` du réseau ; les propriétés (``s`` aux entrées,
``h(p_d, s)``) passent exclusivement par ``PropertyBackend``.

Le composant est enregistré dans ``TESPY_EJECTOR_COMPONENTS`` sous
l'identifiant ``elbel_0d``, sans exiger d'homologue dans le registre
des modèles maison (``components/ejector_models.py``).
"""

from __future__ import annotations

from tespy.components.component import component_registry
from tespy.tools.data_containers import ComponentParameter, MandatoryConstraint

from r718_cycles.components.ejector_point import EjectorPoint
from r718_cycles.components.ejector_tespy.base import EjectorBase
from r718_cycles.components.ejector_tespy.base import EjectorModelDomainError
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.props import PropertyDomainError

# Identifiant de registre du composant Elbel 0D (sans homologue maison).
ELBEL_0D_MODEL_ID: str = "elbel_0d"

# Tolérance relative de la garde de seconde loi : les solutions saines
# mesurent un excédent >= 2e-4 J/(kg K) sur la grille du projet ; la
# tolérance ne couvre que le bruit flottant de la convergence.
_SECOND_LAW_REL_TOL = 1e-9


@component_registry
class Elbel0DEjector(EjectorBase):
    """Éjecteur TESPy 0D au rendement d'Elbel (forme produit).

    Rôle :
        Résoudre le point de l'éjecteur par le solveur TESPy avec la
        corrélation 0D d'Elbel comme unique équation modèle : bilans
        communs hérités (masse, énergie adiabatique) plus le résidu de
        rendement aux états courants des connexions, qui détermine la
        pression de sortie ``p_out``.

    Entrées (unités) :
        in1 primaire et in2 secondaire (SI, via les connexions) ;
        ``eta`` (1, requis, dans [0, 1], sans défaut — fixture du
        côté appelant ``# TODO: verify source``).

    Sorties (unités) :
        out1 mélange (SI) ; paramètre ``w`` calculé (1, taux
        d'entraînement) ; ``model_at_solution()`` retourne un
        ``EjectorPoint`` en ``ok`` ou ``infeasible`` (seconde loi),
        sans aucun nombre dans le cas d'échec.

    Équations :
        Communes : masse totale et énergie adiabatique (base).
        Modèle : ``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s) = 0``
        (forme produit — l'écriture ``eta = w*(h(p_d,s_s)-h_s)/
        (h_m-h(p_d,s_m))`` serait divisée par un dénominateur qui peut
        s'annuler) ; ``h(p_d, ·)`` et ``s`` calculés par
        ``PropertyBackend`` aux valeurs SI courantes. Après convergence,
        garde de seconde loi : ``(1+w)*s_out >= s_m + w*s_s``.

    Hypothèses :
        Rendement ``eta`` unique et constant (modèle 0D, aucune
        géométrie ni section du diffuseur) ; écoulement permanent
        adiabatique sans travail aux ports (bilans de la base) ;
        les états de sortie construits par le bilan ne sont validés
        qu'après coup par la garde de seconde loi.

    Limites :
        Pas d'homologue dans ``components/ejector_models.py`` (registre
        des modèles maison) : enregistré dans ``TESPY_EJECTOR_COMPONENTS``
        sous ``elbel_0d`` et sélectionnable par
        ``get_tespy_ejector_component("elbel_0d")`` ou par construction
        directe. ``eta`` est toujours requis (pas de mode « eta calculé »).
        La garde de seconde loi ne s'exerce qu'après convergence
        (``model_at_solution``), pas pendant les itérations.

    Statuts :
        Paramètre ``eta`` absent : ``TESPyComponentError`` en
        pré-traitement ; débits ou propriétés hors domaine pendant les
        itérations : ``EjectorModelDomainError`` (comportement TESPy
        mesuré par les tests). Après convergence :
        ``model_at_solution()`` retourne ``EjectorPoint(status="ok")``
        si ``(1+w)*s_out >= s_m + w*s_s`` (tolérance relative 1e-9),
        sinon ``EjectorPoint(status="infeasible")`` avec ``reason``
        qualitatif et tous les champs numériques à ``None`` (règle
        n°14) ; débits non positifs : ``EjectorModelDomainError``.

    Références :
        Elbel & Hrnjak (2008), ``# TODO: verify source`` (corrélation
        du rendement 0D, arbitrage C1/D4 du plan accepté).
    """

    model_id: str = ELBEL_0D_MODEL_ID
    _REQUIRED_PARAMS: tuple[str, ...] = ("eta",)

    def get_parameters(self) -> dict:
        """Ajoute le rendement Elbel, requis et borné dans [0, 1]."""
        params = super().get_parameters()
        params["eta"] = ComponentParameter(
            description=(
                "Elbel ejector efficiency (0D correlation). "
                "Required. # TODO: verify source"
            ),
            min_val=0.0,
            max_val=1.0,
            quantity="efficiency",
        )
        return params

    def get_mandatory_constraints(self) -> dict:
        """Contraintes héritées, le résidu Elbel déclarant ``eta``.

        TESPy 0.12.4 ne rend un paramètre réglable par ``set_attr`` que
        s'il porte sa propre équation ou s'il est consommé : déclaré
        dans ``elements`` de la contrainte, ``eta`` est marqué consommé
        à l'initialisation du composant (patron ``HemConstantPressureEjector``).
        """
        constraints = super().get_mandatory_constraints()
        constraints["model_pressure_constraints"] = MandatoryConstraint(
            func=self.model_pressure_func,
            dependents=self.model_pressure_dependents,
            num_eq_sets=1,
            elements=["eta"],
            description="elbel efficiency model outlet pressure constraint",
        )
        return constraints

    def model_pressure_func(self) -> float:
        """Résidu Elbel en forme produit (Pa·J/kg normalisé, sans division).

        ``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s)`` avec
        ``w = m_in2/m_in1`` (débit primaire vérifié strictement positif
        avant toute division) et les propriétés via ``PropertyBackend``.
        """
        primary, secondary = self.inl[0], self.inl[1]
        outlet = self.outl[0]
        m_primary = primary.m.val_SI
        m_secondary = secondary.m.val_SI
        if (
            m_primary is None
            or m_secondary is None
            or m_primary <= 0
            or m_secondary < 0
        ):
            raise EjectorModelDomainError(
                f"elbel0d model domain: unacceptable mass flows at current "
                f"values (m_primary={m_primary!r}, m_secondary={m_secondary!r})"
            )
        w = m_secondary / m_primary
        try:
            s_m = DEFAULT_BACKEND.s("P", primary.p.val_SI, "H", primary.h.val_SI)
            s_s = DEFAULT_BACKEND.s("P", secondary.p.val_SI, "H", secondary.h.val_SI)
            h_motive_at_pd = DEFAULT_BACKEND.h("P", outlet.p.val_SI, "S", s_m)
            h_suction_at_pd = DEFAULT_BACKEND.h("P", outlet.p.val_SI, "S", s_s)
        except PropertyDomainError as exc:
            raise EjectorModelDomainError(
                f"elbel0d model domain: {exc}"
            ) from exc
        eta = float(self.eta.val_SI)
        return (
            eta * (primary.h.val_SI - h_motive_at_pd)
            - w * (h_suction_at_pd - secondary.h.val_SI)
        )

    def model_at_solution(self) -> EjectorPoint:
        """Réévaluation à la solution : garde de seconde loi (post-convergence).

        Vérifie ``(1+w)*s_out >= s_m + w*s_s`` (tolérance relative
        1e-9 sur le second membre) aux valeurs convergées. En cas de
        violation, retourne un ``EjectorPoint`` ``infeasible`` dont le
        ``reason`` est qualitatif et les champs numériques tous ``None``
        (règle n°14) — aucun nombre n'est fabriqué derrière un échec.
        Les propriétés passent par ``PropertyBackend`` ; débits non
        positifs ou propriétés hors domaine lèvent
        ``EjectorModelDomainError`` (patron de la base).
        """
        primary, secondary = self.inl[0], self.inl[1]
        outlet = self.outl[0]
        m_primary = primary.m.val_SI
        m_secondary = secondary.m.val_SI
        if (
            m_primary is None
            or m_secondary is None
            or m_primary <= 0
            or m_secondary < 0
        ):
            raise EjectorModelDomainError(
                f"elbel0d model domain: unacceptable mass flows at solution "
                f"(m_primary={m_primary!r}, m_secondary={m_secondary!r})"
            )
        w = m_secondary / m_primary
        try:
            s_m = DEFAULT_BACKEND.s("P", primary.p.val_SI, "H", primary.h.val_SI)
            s_s = DEFAULT_BACKEND.s("P", secondary.p.val_SI, "H", secondary.h.val_SI)
            s_out = DEFAULT_BACKEND.s("P", outlet.p.val_SI, "H", outlet.h.val_SI)
        except PropertyDomainError as exc:
            raise EjectorModelDomainError(
                f"elbel0d model domain at solution: {exc}"
            ) from exc
        lhs = (1.0 + w) * s_out
        rhs = s_m + w * s_s
        if lhs < rhs - _SECOND_LAW_REL_TOL * abs(rhs):
            return EjectorPoint(
                status="infeasible",
                reason=(
                    "second law violated: (1+w)*s_out < s_m + w*s_s "
                    "at the converged solution"
                ),
                warnings=(),
            )
        return EjectorPoint(
            status="ok",
            reason=None,
            warnings=(),
            h_motive_J_per_kg=float(primary.h.val_SI),
            P_motive_Pa=float(primary.p.val_SI),
            s_motive_J_per_kgK=s_m,
            h_suction_J_per_kg=float(secondary.h.val_SI),
            P_suction_Pa=float(secondary.p.val_SI),
            w=w,
            P_out_Pa=float(outlet.p.val_SI),
        )
