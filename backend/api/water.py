"""Saturation curve of water for the p-h, T-s and p-v diagrams; properties only through PropertyBackend.

All properties are obtained via the :class:`PropertyBackend` protocol
(portability rule): this module never imports CoolProp directly.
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
    """Saturation curve of water between the triple and critical point.

    ``n`` temperatures are linearly spaced from ``T_min_K`` to ``T_max_K``
    (inclusive, the last one exactly ``T_max_K``). At each temperature the
    saturated liquid and vapour states are read from the backend.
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
