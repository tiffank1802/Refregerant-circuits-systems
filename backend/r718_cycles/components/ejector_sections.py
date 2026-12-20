"""Dimensionnement des sections d'un éjecteur déjà évalué (E13)-(E16).

Col au flux massique maximal isentropique, sortie de tuyère sur l'état
réel, mélange sur l'état statique mélangé. Voir docs/ejector_model.md §5.
Ce module est séparé seulement pour garder les fichiers petits ;
``ejector.py`` réexporte ``ejector_sections``.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass
from typing import TYPE_CHECKING

# Littéral dupliqué (non importé) pour éviter un import circulaire avec
# ejector.py, qui réexporte ce module en fin de fichier.
HEM_WARNING = "HEM assumed; non-equilibrium condensation not modeled"

from r718_cycles.props import PropertyBackend, PropertyDomainError
from r718_cycles.types import Status

if TYPE_CHECKING:  # l'import à l'exécution serait circulaire (ejector réexporte ce module)
    from r718_cycles.components.ejector import EjectorPoint

_SCAN_POINTS = 200
_REL_TOL = 1e-12  # tolérance de largeur en ln(P) pour la section dorée
_MAX_ITER = 200


@dataclass(frozen=True)
class EjectorSections:
    """Sections calculées pour un point éjecteur ``ok``.

Rôle :
    Tient les aires du col, de la sortie de tuyère et du mélange, leurs
    rapports, et le flux massique maximal G au col, au débit moteur demandé.

Entrées (champs, unités) :
    ``status``/``reason``/``warnings`` ; les aires (m²) et rapports (1)
    sont None sauf si ``status`` vaut ``ok``.

Sorties (champs, unités) :
    ``throat_area_m2``, ``nozzle_exit_area_m2``, ``mixing_area_m2`` (m²) ;
    ``nozzle_exit_to_throat_ratio``, ``mixing_to_throat_ratio`` (1) ;
    ``G_max_kg_per_m2s`` (kg/(m² s)) ; ``P_throat_Pa`` (Pa) ;
    ``m_motive_kg_per_s`` (kg/s).

Équations :
    (E13) flux massique isentropique et son maximum, (E14) aire du col,
    (E15) aire de sortie de tuyère, (E16) aire de mélange — voir
    docs/ejector_model.md §5.

Hypothèses :
    Col sur la détente isentropique HEM, sans eta_nozzle (choix documenté
    en §5 du modèle) ; aires proportionnelles au débit moteur.

Limites :
    Le col isentropique est indicatif (le col réel est en amont de la
    sortie, où les pertes existent déjà partiellement) ; aucun nombre de
    Mach ; les sections sont des conséquences du point calculé et ne
    contraignent pas w.

Statuts :
    ``infeasible`` si le point n'est pas ``ok``, si le débit moteur est
    <= 0, si le maximum de G n'est pas intérieur (E13) ou si G_max <= 0 ;
    ``out_of_domain`` si un état sort du domaine du backend.

Références :
    TODO: à compléter après vérification des sources.
"""

    status: Status
    reason: str | None
    warnings: tuple[str, ...] = (HEM_WARNING,)
    throat_area_m2: float | None = None
    nozzle_exit_area_m2: float | None = None
    mixing_area_m2: float | None = None
    nozzle_exit_to_throat_ratio: float | None = None
    mixing_to_throat_ratio: float | None = None
    G_max_kg_per_m2s: float | None = None
    P_throat_Pa: float | None = None
    m_motive_kg_per_s: float | None = None


def ejector_sections(
    backend: PropertyBackend, point: EjectorPoint, m_motive_kg_per_s: float
) -> EjectorSections:
    """Calcule les sections d'un éjecteur pour un débit moteur donné.

Rôle :
    Transforme un ``EjectorPoint`` (E1)-(E12) en aires (E13)-(E16).

Entrées (unités) :
    ``backend`` (PropertyBackend) ; ``point`` (EjectorPoint ok, états en
    SI) ; ``m_motive_kg_per_s`` (kg/s) : débit moteur de dimensionnement.

Sorties (unités) :
    ``EjectorSections`` : aires en m², rapports en 1, ``G_max`` en
    kg/(m² s), ``P_throat_Pa`` en Pa. Les aires sont proportionnelles à
    ``m_motive_kg_per_s``.

Équations :
    (E13) G(P) = rho(P, s_m)·sqrt(2·(h_m − h(P, s_m))) et son maximum ;
    (E14) A_col = m_m/G_max ; (E15) A_1 = m_m/(rho_1·u_1) ;
    (E16) A_mix = (1+w)·m_m/(rho_mix·u_mix).

Hypothèses :
    Col isentropique HEM sans eta_nozzle ; sortie de tuyère sur l'état
    réel (eta_nozzle appliqué via le point) ; mélange sur l'état statique.

Limites :
    Voir la classe : col indicatif, pas de Mach, sections non contraignantes.

Statuts :
    ``infeasible`` si le point n'est pas ``ok``, si le débit est <= 0 ou
    non fini, ou si le maximum de (E13) n'est pas intérieur ;
    ``out_of_domain`` si un appel backend échoue. Un type faux lève
    ``TypeError`` (erreur de programmation).

Références :
    TODO: à compléter après vérification des sources (voir docs/ejector_model.md, (E13)-(E16)).
"""
    if isinstance(m_motive_kg_per_s, bool) or not isinstance(
        m_motive_kg_per_s, numbers.Real
    ):
        raise TypeError(
            f"m_motive_kg_per_s must be a real number, got {type(m_motive_kg_per_s).__name__}"
        )
    if (
        point.status != "ok"
        or point.nozzle_exit_state is None
        or point.mixed_state is None
        or point.u_motive_m_per_s is None
        or point.u_mix_m_per_s is None
        or point.s_motive_J_per_kgK is None
        or point.h_motive_J_per_kg is None
        or point.P_motive_Pa is None
        or point.P_suction_Pa is None
        or point.w is None
    ):
        return EjectorSections(
            status="infeasible",
            reason=f"ejector point is not ok (status={point.status!r}, reason={point.reason!r})",
        )
    m_m = float(m_motive_kg_per_s)
    if not math.isfinite(m_m) or m_m <= 0.0:
        return EjectorSections(
            status="infeasible",
            reason=f"m_motive_kg_per_s must be positive and finite, got {m_m!r}",
        )

    hm, pm, ps = point.h_motive_J_per_kg, point.P_motive_Pa, point.P_suction_Pa
    s_m = point.s_motive_J_per_kgK

    def mass_flux(p_pa: float) -> float:
        # (E13) Appels mono-sortie : mêmes h et rho, moins d'appels PropsSI.
        dh = hm - backend.h("P", p_pa, "S", s_m)
        if dh <= 0.0:
            return 0.0
        return backend.rho("P", p_pa, "S", s_m) * math.sqrt(2.0 * dh)

    try:
        log_ps, log_pm = math.log(ps), math.log(pm)
        scan_p = [
            math.exp(log_ps + i * (log_pm - log_ps) / (_SCAN_POINTS - 1))
            for i in range(_SCAN_POINTS)
        ]
        scan_g = [mass_flux(p) for p in scan_p]
    except PropertyDomainError as exc:
        return EjectorSections(status="out_of_domain", reason=str(exc))
    # (E13) Le maximum doit être intérieur : un maximum au bord n'est pas un col physique.
    best_idx = max(range(_SCAN_POINTS), key=lambda i: scan_g[i])
    if best_idx == 0 or best_idx == _SCAN_POINTS - 1:
        return EjectorSections(
            status="infeasible",
            reason=(
                "HEM throat mass-flux maximum is not interior to the "
                f"pressure range [P_s, P_m] (scan maximum at index {best_idx})"
            ),
        )

    # (E13) Raffinement en section dorée sur ln(P) dans les cellules voisines du scan.
    try:
        a, b = math.log(scan_p[best_idx - 1]), math.log(scan_p[best_idx + 1])
        inv_phi = (math.sqrt(5.0) - 1.0) / 2.0
        c = b - inv_phi * (b - a)
        d = a + inv_phi * (b - a)
        fc, fd = mass_flux(math.exp(c)), mass_flux(math.exp(d))
        for _ in range(_MAX_ITER):
            if b - a <= _REL_TOL:
                break
            if fc < fd:
                a, c, fc = c, d, fd
                d = a + inv_phi * (b - a)
                fd = mass_flux(math.exp(d))
            else:
                b, d, fd = d, c, fc
                c = b - inv_phi * (b - a)
                fc = mass_flux(math.exp(c))
        p_throat = math.exp(0.5 * (a + b))
        g_max = mass_flux(p_throat)
    except PropertyDomainError as exc:
        return EjectorSections(status="out_of_domain", reason=str(exc))
    if g_max <= 0.0 or not math.isfinite(g_max):
        return EjectorSections(
            status="infeasible", reason=f"non-positive throat mass flux G_max={g_max!r}"
        )

    # (E14) Aire du col au flux maximal.
    a_throat = m_m / g_max
    # (E15) Aire de sortie sur l'état réel (rho_1, u_1).
    a_exit = m_m / (point.nozzle_exit_state.rho_kg_per_m3 * point.u_motive_m_per_s)
    # (E16) Aire de mélange au débit total (1+w)·m_m.
    a_mix = m_m * (1.0 + point.w) / (point.mixed_state.rho_kg_per_m3 * point.u_mix_m_per_s)
    return EjectorSections(
        status="ok",
        reason=None,
        throat_area_m2=a_throat,
        nozzle_exit_area_m2=a_exit,
        mixing_area_m2=a_mix,
        nozzle_exit_to_throat_ratio=a_exit / a_throat,
        mixing_to_throat_ratio=a_mix / a_throat,
        G_max_kg_per_m2s=g_max,
        P_throat_Pa=p_throat,
        m_motive_kg_per_s=m_m,
    )
