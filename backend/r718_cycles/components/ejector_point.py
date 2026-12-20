"""Composant éjecteur 1D (équilibre homogène, HEM) : point de fonctionnement.

Modèle à mélange à pression constante, en un point de conception unique.
Voir docs/ejector_model.md pour les équations (E1)-(E12), les hypothèses
et les limites : tuyère motrice (E1-E4), écoulement secondaire au repos
(E5), chambre de mélange (E6-E9), diffuseur (E10-E12). Le dimensionnement
des sections (E13-E16) est dans ``ejector_sections.py``.

Coordonnées : enthalpies en J/kg, pressions en Pa, vitesses en m/s,
entropies en J/(kg K), titres sans dimension.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass
from functools import lru_cache

from r718_cycles.props import FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Status

HEM_WARNING = "HEM assumed; non-equilibrium condensation not modeled"

_ROOT_REL_TOL = 1e-12  # log-space width tolerance for the diffuser root find
_ROOT_MAX_ITER = 200
_SCAN_POINTS = 200


@dataclass(frozen=True)
class EjectorPoint:
    """Point de fonctionnement 1D d'un éjecteur (HEM).

Rôle :
    Tient les états calculés (sortie de tuyère, mélange statique, sortie
    du diffuseur), les vitesses et la pression de sortie d'un point de conception.

Entrées (champs recopiés, unités) :
    ``status``/``reason``/``warnings`` ; ``h_motive_J_per_kg`` (J/kg),
    ``P_motive_Pa`` (Pa), ``s_motive_J_per_kgK`` (J/(kg K)),
    ``h_suction_J_per_kg`` (J/kg), ``P_suction_Pa`` (Pa), ``w`` (1).

Sorties (champs, unités) :
    ``nozzle_exit_state``, ``mixed_state``, ``outlet_state`` (FluidState, SI) ;
    ``u_motive_m_per_s``, ``u_mix_m_per_s`` (m/s) ; ``x_nozzle_exit`` (1 ou None) ;
    ``h0_mix_J_per_kg``, ``h_mix_J_per_kg``, ``h_out_s_J_per_kg`` (J/kg) ;
    ``s_mix_J_per_kgK`` (J/(kg K)) ; ``P_out_Pa`` (Pa) ;
    ``diffuser_root_iterations`` (1).

Équations :
    (E1)-(E12) de docs/ejector_model.md, calculées par ``_ejector_point_impl``.

Hypothèses :
    HEM, écoulement 1D permanent adiabatique, aspiration au repos (E5),
    mélange à pression constante, sortie du diffuseur à l'arrêt (E12).

Limites :
    Aucun nombre de Mach (son diphasique non fiable dans CoolProp) ;
    pas de choc ni de blocage de l'écoulement secondaire ; vitesses de
    tuyère supérieures à 1000 m/s irréalistes en HEM.

Statuts :
    ``ok`` si les états sont calculés ; ``infeasible``/``out_of_domain``
    sinon, avec ``reason`` (les champs numériques sont alors None).

Références :
    TODO: à compléter après vérification des sources.
"""

    status: Status
    reason: str | None
    warnings: tuple[str, ...] = (HEM_WARNING,)
    # Entrées recopiées pour le dimensionnement des sections.
    h_motive_J_per_kg: float | None = None
    P_motive_Pa: float | None = None
    h_suction_J_per_kg: float | None = None
    P_suction_Pa: float | None = None
    w: float | None = None
    s_motive_J_per_kgK: float | None = None
    # Point calculé.
    nozzle_exit_state: FluidState | None = None
    mixed_state: FluidState | None = None
    outlet_state: FluidState | None = None
    u_motive_m_per_s: float | None = None
    u_mix_m_per_s: float | None = None
    x_nozzle_exit: float | None = None
    h0_mix_J_per_kg: float | None = None
    h_mix_J_per_kg: float | None = None
    h_out_s_J_per_kg: float | None = None
    s_mix_J_per_kgK: float | None = None
    P_out_Pa: float | None = None
    diffuser_root_iterations: int = 0


def _failure(point_status: Status, reason: str) -> EjectorPoint:
    """Point en échec : statut et raison, aucun champ numérique."""
    return EjectorPoint(status=point_status, reason=reason)


def _check_numbers(values: dict[str, float]) -> str | None:
    """Rejette les types faux (TypeError) ; signale les valeurs non finies."""
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
        if not math.isfinite(float(value)):
            return f"{name} must be finite, got {value!r}"
    return None


def _ejector_point_impl(
    backend: PropertyBackend,
    h_motive_J_per_kg: float,
    P_motive_Pa: float,
    h_suction_J_per_kg: float,
    P_suction_Pa: float,
    w: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
) -> EjectorPoint:
    """Calcule le point éjecteur sans cache (voir ``ejector_point``).

Rôle :
    Applique (E1)-(E12) pour un taux d'entraînement ``w`` donné.

Entrées (unités) :
    ``backend`` (PropertyBackend) ; ``h_motive_J_per_kg`` (J/kg) et
    ``P_motive_Pa`` (Pa) : état d'arrêt moteur ; ``h_suction_J_per_kg``
    (J/kg) et ``P_suction_Pa`` (Pa) : état d'arrêt aspiré ;
    ``w`` (1) : rapport des débits aspiré/moteur ; ``eta_nozzle``,
    ``eta_mix``, ``eta_diffuser`` (1) : rendements, requis, sans défaut.

Sorties (unités) :
    ``EjectorPoint`` : ``status``/``reason``/``warnings`` ;
    ``nozzle_exit_state``, ``mixed_state``, ``outlet_state`` (états SI :
    K, Pa, J/kg, J/(kg K), kg/m3, titre 1 ou None) ;
    ``u_motive_m_per_s`` et ``u_mix_m_per_s`` (m/s) ; ``x_nozzle_exit``
    (1 ou None) ; ``h0_mix_J_per_kg``, ``h_mix_J_per_kg``,
    ``h_out_s_J_per_kg`` (J/kg) ; ``s_mix_J_per_kgK`` (J/(kg K)) ;
    ``P_out_Pa`` (Pa) ; ``diffuser_root_iterations`` (1) ; champs
    d'entrée recopiés (mêmes unités).

Équations :
    (E1) entropie motrice ; (E2) détente isentropique ; (E3) enthalpie
    réelle de sortie de tuyère ; (E4) vitesse de sortie ; (E5) aspiration
    au repos ; (E6) quantité de mouvement du mélange ; (E7) énergie totale
    du mélange ; (E8) enthalpie statique mélangée ; (E9) entropie mélangée ;
    (E10) enthalpie de recompression partielle ; (E11) pression de sortie
    par recherche de racine sur s(P, h) ; (E12) sortie à l'arrêt h0_mix.

Hypothèses :
    HEM partout ; tuyère adaptée à P_s ; mélange à pression constante
    P_s, complet et uniforme en fin de section ; diffuseur adiabatique à
    vitesse de sortie nulle ; rendements constants fournis par l'appelant.

Limites :
    Condensation/flash hors équilibre non modélisés (vitesses ~1000 m/s) ;
    pas de nombre de Mach en diphasique ; pas de choc explicite (absorbé
    dans eta_mix/eta_diffuser) ; pas de blocage de l'écoulement secondaire.

Statuts :
    ``infeasible`` si un rendement est hors (0, 1], si ``w < 0``, si
    ``P_m <= P_s``, si la chute isentropique est <= 0, si ``h_mix < hf(P_s)``
    (E8) ou si le résidu en P_m est positif au-delà de la tolérance (E11 :
    « P_out would exceed the motive pressure; not physical for an
    adiabatic diffuser ») ; ``out_of_domain`` si un état sort du domaine
    du backend. Les types faux lèvent ``TypeError``.

Références :
    TODO: à compléter après vérification des sources (voir docs/ejector_model.md, (E1)-(E12)).
"""
    problem = _check_numbers(
        {
            "h_motive_J_per_kg": h_motive_J_per_kg,
            "P_motive_Pa": P_motive_Pa,
            "h_suction_J_per_kg": h_suction_J_per_kg,
            "P_suction_Pa": P_suction_Pa,
            "w": w,
            "eta_nozzle": eta_nozzle,  # rendement de tuyère (détente motrice)
            "eta_mix": eta_mix,  # rendement de transfert de quantité de mouvement au mélange
            "eta_diffuser": eta_diffuser,  # rendement de récupération cinétique du diffuseur
        }
    )
    if problem is not None:
        return _failure("infeasible", problem)
    hm, pm = float(h_motive_J_per_kg), float(P_motive_Pa)
    hs, ps = float(h_suction_J_per_kg), float(P_suction_Pa)
    w_f = float(w)
    for name, eta in (
        ("eta_nozzle", eta_nozzle),
        ("eta_mix", eta_mix),
        ("eta_diffuser", eta_diffuser),
    ):
        if not (0.0 < float(eta) <= 1.0):
            return _failure("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    if w_f < 0.0:
        return _failure("infeasible", f"w must be >= 0, got {w_f!r}")
    if pm <= 0.0 or ps <= 0.0:
        return _failure(
            "infeasible", f"pressures must be positive (got P_m={pm!r}, P_s={ps!r})"
        )
    if pm <= ps:
        return _failure(
            "infeasible",
            f"motive pressure must exceed suction pressure (P_m={pm!r} <= P_s={ps!r})",
        )

    try:
        # (E1) Entropie de l'état moteur d'arrêt : elle fixe la détente isentropique.
        motive_state = backend.state("P", pm, "H", hm)
        s_m = motive_state.s_J_per_kgK
        # (E2) Détente isentropique jusqu'à P_s : référence de la chute maximale.
        nozzle_isentropic = backend.state("P", ps, "S", s_m)
        dh_isentropic = hm - nozzle_isentropic.h_J_per_kg
        # (E2/E3) Sans chute isentropique positive, la tuyère ne peut pas accélérer le jet.
        if dh_isentropic <= 0.0:
            return _failure(
                "infeasible",
                "isentropic nozzle enthalpy drop is non-positive "
                f"(h_m - h_1s = {dh_isentropic!r} J/kg)",
            )
        # (E3) Seule la fraction eta_nozzle de la chute devient de l'énergie cinétique utile.
        h_1 = hm - float(eta_nozzle) * dh_isentropic
        # (E4) Vitesse issue du bilan d'énergie totale de la tuyère adiabatique.
        u_m = math.sqrt(2.0 * (hm - h_1))
        # (E3/E4) État réel de sortie : titre et densité servent à (E15), les sections.
        nozzle_exit = backend.state("P", ps, "H", h_1)

        # (E6) Quantité de mouvement : l'aspiration entre à vitesse nulle (E5), d'où 1/(1+w).
        u_mix = float(eta_mix) * u_m / (1.0 + w_f)
        # (E7) Énergie totale du mélange : enthalpies d'arrêt pondérées par les débits.
        h0_mix = (hm + w_f * hs) / (1.0 + w_f)
        # (E8) Enthalpie statique : l'énergie cinétique du mélange est soustraite du total.
        h_mix = h0_mix - 0.5 * u_mix**2
        saturated_liquid = backend.state("P", ps, "Q", 0.0)
        # Garde (E8) : sous hf(P_s), l'état mélangé serait un liquide sous-refroidi incohérent.
        if h_mix < saturated_liquid.h_J_per_kg:
            return _failure(
                "infeasible",
                "static mixed enthalpy h_mix is below the saturated-liquid "
                f"enthalpy at P_s (h_mix={h_mix!r} < hf(P_s)="
                f"{saturated_liquid.h_J_per_kg!r} J/kg)",
            )
        # (E9) Entropie de l'état statique mélangé : référence du diffuseur.
        mixed = backend.state("P", ps, "H", h_mix)
        s_mix = mixed.s_J_per_kgK
        # (E10) Seule la fraction eta_diffuser de l'énergie cinétique est récupérée en pression.
        h_out_s = h_mix + float(eta_diffuser) * 0.5 * u_mix**2

        def entropy_residual(p_pa: float) -> float:
            # (E11) Un seul appel mono-sortie suffit : seul s(P, h_out_s) est utilisé.
            # Single-output call: identical entropy value, ~6x fewer PropsSI calls.
            return backend.s("P", p_pa, "H", h_out_s) - s_mix

        # (E11) Bracket [P_s, P_m] : le résidu décroît avec P à enthalpie fixée.
        # Bracket P_out in [P_s, P_m]: residual >= 0 at P_s, decreasing in P.
        # A positive residual at P_m beyond tolerance would mean P_out > P_m,
        # impossible for an adiabatic diffuser: infeasible, never widened.
        iterations = 0
        tol = 1e-9 * max(1.0, abs(s_mix))
        if abs(entropy_residual(ps)) <= tol:
            p_out = ps
        else:
            residual_pm = entropy_residual(pm)
            if residual_pm > tol:
                return _failure(
                    "infeasible",
                    "P_out would exceed the motive pressure; not physical "
                    "for an adiabatic diffuser",
                )
            if residual_pm >= -tol:
                p_out = pm  # ideal limit (all efficiencies 1, w -> 0)
            else:
                log_lo, log_hi = math.log(ps), math.log(pm)
                for iterations in range(1, _ROOT_MAX_ITER + 1):
                    log_mid = 0.5 * (log_lo + log_hi)
                    if entropy_residual(math.exp(log_mid)) > 0.0:
                        log_lo = log_mid
                    else:
                        log_hi = log_mid
                    if log_hi - log_lo <= _ROOT_REL_TOL:
                        break
                p_out = math.exp(0.5 * (log_lo + log_hi))
        # (E12) Sortie à l'arrêt : h_out = h0_mix (diffuseur adiabatique, vitesse nulle).
        outlet = backend.state("P", p_out, "H", h0_mix)
    except PropertyDomainError as exc:
        return _failure("out_of_domain", str(exc))

    return EjectorPoint(
        status="ok",
        reason=None,
        h_motive_J_per_kg=hm,
        P_motive_Pa=pm,
        h_suction_J_per_kg=hs,
        P_suction_Pa=ps,
        w=w_f,
        s_motive_J_per_kgK=s_m,
        nozzle_exit_state=nozzle_exit,
        mixed_state=mixed,
        outlet_state=outlet,
        u_motive_m_per_s=u_m,
        u_mix_m_per_s=u_mix,
        x_nozzle_exit=nozzle_exit.x,
        h0_mix_J_per_kg=h0_mix,
        h_mix_J_per_kg=h_mix,
        h_out_s_J_per_kg=h_out_s,
        s_mix_J_per_kgK=s_mix,
        P_out_Pa=p_out,
        diffuser_root_iterations=iterations,
    )


@lru_cache(maxsize=50000)
def ejector_point(
    backend: PropertyBackend,
    h_motive_J_per_kg: float,
    P_motive_Pa: float,
    h_suction_J_per_kg: float,
    P_suction_Pa: float,
    w: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
) -> EjectorPoint:
    """Point éjecteur mémoïsé.

Rôle :
    Calcule le point éjecteur (E1)-(E12) pour un taux d'entraînement ``w``
    donné, avec mise en cache des appels identiques : le balayage en w
    (40 points) est partagé entre tous les points de grille ayant les
    mêmes états d'arrêt moteur/aspiré.

Entrées (unités) :
    ``backend`` : backend de propriétés (PropertyBackend) ;
    ``h_motive_J_per_kg`` (J/kg) et ``P_motive_Pa`` (Pa) : état d'arrêt
    moteur ; ``h_suction_J_per_kg`` (J/kg) et ``P_suction_Pa`` (Pa) :
    état d'arrêt aspiré ; ``w`` (1) : rapport débit aspiré/débit moteur ;
    ``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` (1) : rendements
    requis, sans défaut.

Sorties (unités) :
    ``EjectorPoint`` : ``status``/``reason``/``warnings`` ;
    ``nozzle_exit_state``, ``mixed_state``, ``outlet_state`` (états SI :
    K, Pa, J/kg, J/(kg K), kg/m3, titre en 1 ou None) ;
    ``u_motive_m_per_s`` et ``u_mix_m_per_s`` (m/s) ; ``x_nozzle_exit``
    (1 ou None) ; ``h0_mix_J_per_kg``, ``h_mix_J_per_kg``,
    ``h_out_s_J_per_kg`` (J/kg) ; ``s_mix_J_per_kgK`` (J/(kg K)) ;
    ``P_out_Pa`` (Pa) ; ``diffuser_root_iterations`` (1) ; champs
    d'entrée recopiés (mêmes unités). Des appels répétés aux mêmes
    entrées exactes renvoient le même objet immuable.

Équations :
    (E1) entropie motrice ; (E2) détente isentropique ; (E3) enthalpie
    réelle de sortie de tuyère ; (E4) vitesse de sortie ; (E5) aspiration
    au repos ; (E6) quantité de mouvement du mélange ; (E7) énergie
    totale du mélange ; (E8) enthalpie statique mélangée ; (E9) entropie
    mélangée ; (E10) enthalpie de recompression partielle ; (E11) pression
    de sortie par recherche de racine sur s(P, h) ; (E12) sortie à l'arrêt
    h0_mix. Détail : docs/ejector_model.md.

Hypothèses :
    Équilibre homogène (HEM) ; écoulement 1D permanent adiabatique ;
    tuyère adaptée à P_s ; mélange à pression constante avec u_s = 0 (E5) ;
    rendements constants fournis par l'appelant ; sortie du diffuseur à
    vitesse nulle (E12). Le cache (50000 entrées) ne change aucun résultat.

Limites :
    Condensation/flash hors équilibre non modélisés (vitesses de tuyère
    ~1000 m/s) ; aucun nombre de Mach (son diphasique non fiable) ;
    pas de choc explicite ; pas de blocage de l'écoulement secondaire
    (w algébrique) ; cache local au processus (perdu à l'arrêt).

Statuts :
    ``infeasible`` si un rendement est hors (0, 1], si w < 0, si
    P_m <= P_s, si la chute isentropique est <= 0, si h_mix < hf(P_s) (E8)
    ou si le résidu en P_m dépasse la tolérance (E11) ;
    ``out_of_domain`` si un état sort du domaine du backend. Les types
    faux lèvent ``TypeError``.

Références :
    TODO: à compléter après vérification des sources.
"""
    return _ejector_point_impl(
        backend, h_motive_J_per_kg, P_motive_Pa, h_suction_J_per_kg,
        P_suction_Pa, w, eta_nozzle, eta_mix, eta_diffuser,
    )

