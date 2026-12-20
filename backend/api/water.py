"""Courbe de saturation de l'eau pour les diagrammes p-h, T-s et p-v.

Toutes les propriétés passent par ``PropertyBackend`` (le module ne connaît
pas CoolProp) ; les bornes triple-point/critique sont lues dans le backend.
"""

from __future__ import annotations

from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError

from api.errors import ApiError
from api.schemas_http import SaturationOut

__all__ = ["saturation_curve"]


def saturation_curve(
    T_min_K: float,
    T_max_K: float,
    n: int,
    max_points: int,
    backend: PropertyBackend | None = None,
) -> SaturationOut:
    """Courbe de saturation de l'eau entre T_min et T_max.

Rôle :
    À utiliser pour fournir aux diagrammes p-h, T-s et p-v les deux
    branches de la courbe de saturation de l'eau. Toutes les
    propriétés passent par PropertyBackend, et les températures
    extrêmes restent dans le domaine liquide-vapeur.
Entrées (unités) :
    ``T_min_K``/``T_max_K`` (K) avec T_min >= point triple et
    T_max < point critique ; ``n`` (1, 2..max_points) ; ``max_points``
    (1) ; ``backend`` optionnel.

Sorties (unités) :
    ``SaturationOut`` : tableaux T_K (K), P_Pa (Pa), hf/hg (J/kg),
    sf/sg (J/(kg K)), vf/vg (m3/kg), et les deux températures de borne.

Équations :
    Aux températures linéairement espacées : états (T, Q=0) et (T, Q=1) du
    backend ; P, h, s lus directement, v = 1/rho de chaque état saturé.

Hypothèses :
    Le dernier point est forcé à exactement T_max_K.

Limites :
    Aucun point au-delà du critique (exclu) ni sous le triple.

Statuts :
    ``ApiError`` 422 out_of_bounds (champ fautif nommé) ; 422
    out_of_domain si un état saturé sort du domaine du backend.

Références :
    TODO: à compléter après vérification des sources.
"""
    if backend is None:
        backend = DEFAULT_BACKEND
    t_triple = backend.triple_point_temperature()
    t_crit = backend.critical_temperature()

    if n < 2 or n > max_points:
        raise ApiError(
            422, "out_of_bounds", f"n must be between 2 and {max_points}", field="n"
        )
    if T_min_K < t_triple:
        raise ApiError(
            422,
            "out_of_bounds",
            f"T_min_K must be at least the triple-point temperature ({t_triple} K)",
            field="T_min_K",
        )
    if T_max_K >= t_crit:
        raise ApiError(
            422,
            "out_of_bounds",
            f"T_max_K must be below the critical temperature ({t_crit} K)",
            field="T_max_K",
        )
    if T_min_K >= T_max_K:
        raise ApiError(422, "out_of_bounds", "T_min_K must be below T_max_K", field="T_min_K")

    step = (T_max_K - T_min_K) / (n - 1)
    temps: list[float] = [T_min_K + i * step for i in range(n - 1)]
    temps.append(T_max_K)

    pressures: list[float] = []
    hf_values: list[float] = []
    hg_values: list[float] = []
    sf_values: list[float] = []
    sg_values: list[float] = []
    vf_values: list[float] = []
    vg_values: list[float] = []

    for T in temps:
        try:
            liquid = backend.state("T", T, "Q", 0.0)
            vapor = backend.state("T", T, "Q", 1.0)
            p = liquid.P_Pa
            hf = liquid.h_J_per_kg
            hg = vapor.h_J_per_kg
            sf = liquid.s_J_per_kgK
            sg = vapor.s_J_per_kgK
            vf = 1.0 / liquid.rho_kg_per_m3
            vg = 1.0 / vapor.rho_kg_per_m3
        except PropertyDomainError as exc:
            raise ApiError(
                422,
                "out_of_domain",
                f"saturation properties not available at T = {T} K: {exc}",
                field="T_max_K",
            ) from exc
        pressures.append(p)
        hf_values.append(hf)
        hg_values.append(hg)
        sf_values.append(sf)
        sg_values.append(sg)
        vf_values.append(vf)
        vg_values.append(vg)

    return SaturationOut(
        T_triple_K=t_triple,
        T_critical_K=t_crit,
        T_K=temps,
        P_Pa=pressures,
        hf_J_per_kg=hf_values,
        hg_J_per_kg=hg_values,
        sf_J_per_kgK=sf_values,
        sg_J_per_kgK=sg_values,
        vf_m3_per_kg=vf_values,
        vg_m3_per_kg=vg_values,
    )
