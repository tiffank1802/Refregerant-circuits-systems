"""Extraction des points d'état contigus 1..12 du cycle C1 TESPy V2 (SI).

Convertit les états convergés des connexions TESPy du réseau C1 V2
(``c1_return_pump.py``) en une séquence ordonnée de ``StatePoint`` conformes
au contrat JSON du projet (numérotation contiguë de 1 à 12, rôles stables,
propriétés calculées exclusivement via ``PropertyBackend``).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from r718_cycles.cycles.common import to_state_point
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import StatePoint

if TYPE_CHECKING:
    from r718_cycles.cycles_tespy.c1_return_pump import C1ReturnPumpNetwork

# Ordre de boucle officiel (règle n°11) : (index, clé_connexion, rôle, libellé).
_C1_V2_STATE_SPEC: tuple[tuple[int, str, str, str], ...] = (
    (1, "ev_out", "evap_outlet", "evaporator outlet / ejector suction"),
    (2, "pump_out", "ejector_motive_in", "motive pump outlet / ejector primary inlet"),
    (3, "ej_out", "ejector_outlet", "ejector discharge / separator inlet"),
    (4, "sep_vapor", "sep_vapor_out", "separator vapour outlet / compressor suction"),
    (5, "sep_liquid", "sep_liquid_out", "separator liquid outlet / return pump suction"),
    (6, "comp_out", "comp_discharge", "compressor discharge / condenser vapour inlet"),
    (7, "ret_pump_out", "return_pump_out", "return pump discharge / condenser liquid inlet"),
    (8, "cond_in", "cond_inlet", "condenser inlet (merged streams)"),
    (9, "cond_out", "cond_outlet", "condenser outlet / flow splitter inlet"),
    (10, "motive_in", "motive_pump_in", "motive pump suction"),
    (11, "evap_feed", "evap_feed", "evaporator feed valve inlet"),
    (12, "ev_in", "evap_inlet", "evaporator inlet (after expansion valve)"),
)


def build_c1_v2_state_points(
    built: C1ReturnPumpNetwork,
    scale: float,
) -> tuple[tuple[StatePoint, ...], str | None]:
    """Construit les 12 points d'état contigus en SI depuis le réseau TESPy V2 convergé.

    Rôle :
    À utiliser après convergence et validation de seconde loi du cycle
    C1 TESPy V2 pour produire la séquence complète des points d'état
    1..12 exigée par le contrat JSON (règle n°11). Toutes les propriétés
    thermodynamiques sont évaluées par ``DEFAULT_BACKEND`` à partir des
    grandeurs intensives convergées de chaque connexion TESPy.

    Entrées (unités) :
    ``built`` (``C1ReturnPumpNetwork``, réseau TESPy convergé) ;
    ``scale`` (float > 0, facteur d'échelle linéaire appliqué aux débits,
    inutilisé pour les propriétés intensives T, P, h, s, rho, x).

    Sorties (unités) :
    ``(state_points, None)`` : tuple de 12 ``StatePoint`` en SI (K, Pa,
    J/kg, J/(kg K), kg/m3) ; ou ``((), raison)`` si une propriété sort du
    domaine ou n'est pas finie.

    Équations :
    Pour chaque connexion, lecture de ``p`` (Pa) et ``h`` (J/kg) depuis
    la solution TESPy, puis appel ``DEFAULT_BACKEND.state("P", p, "H", h)``
    pour obtenir T, s, rho et le titre x (None en monophasique).

    Hypothèses :
    Les connexions du réseau TESPy convergé portent des valeurs SI
    finies et cohérentes avec le modèle eau pure R718.

    Limites :
    Ne vérifie ni la convergence du réseau ni la seconde loi ; suppose
    ces contrôles effectués en amont par ``_extract_and_scale``.

    Statuts :
    Retourne ``((), message)`` si ``PropertyDomainError`` ou valeur non
    finie est rencontrée, sans lever d'exception.

    Références :
    ``docs/contract.md`` (points d'état) ; ``cycles_tespy/c1_return_pump.py``.
    """
    _ = scale  # les points d'état sont intensifs (débits portés par Result)
    props = DEFAULT_BACKEND
    points: list[StatePoint] = []
    for index, conn_key, role, label in _C1_V2_STATE_SPEC:
        conn = built.conns[conn_key]
        p_val = float(conn.p.val)
        h_val = float(conn.h.val)
        if not (math.isfinite(p_val) and math.isfinite(h_val) and p_val > 0.0):
            return (), f"non-finite state on connection {conn_key!r}"
        try:
            st = props.state("P", p_val, "H", h_val)
        except PropertyDomainError as exc:
            return (), f"property domain error at {conn_key!r}: {exc}"
        x_raw = st.x
        if x_raw is not None and not (0.0 <= x_raw <= 1.0):
            st = type(st)(
                T_K=st.T_K,
                P_Pa=st.P_Pa,
                h_J_per_kg=st.h_J_per_kg,
                s_J_per_kgK=st.s_J_per_kgK,
                rho_kg_per_m3=st.rho_kg_per_m3,
                x=None,
            )
        points.append(to_state_point(index, label, st, role))
    return tuple(points), None


__all__ = ["build_c1_v2_state_points"]
