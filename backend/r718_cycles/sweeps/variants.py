"""Named cycle variants for sweeps.

A :class:`Variant` bundles a topology with a parameter builder mapping
``(T_evap_K, T_cond_K)`` to the cycle parameter mapping, plus the metadata
(generator temperature, P_mid exponent, stage count) recorded per sweep
row. Efficiencies and ejector/pump fixtures are **required** arguments of
:func:`default_variants` — never defaults (AGENTS.md Rule 12).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend

CELSIUS_OFFSET_K = 273.15


@dataclass(frozen=True)
class Variant:
    """One named sweep variant of a registered topology."""

    name: str
    topology_id: str
    params_builder: Callable[[float, float], Mapping[str, float]]
    t_gen_K: float | None = None
    p_mid_exponent: float | None = None
    n_stages: int | None = None


def default_variants(
    *,
    eta_is: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
    eta_pump: float,
    intercooler_sink_K: float,
    intercooler_approach_K: float,
    t_gen_C: Sequence[float],
    boost_p_mid_exponents: Sequence[float] = (1.0 / 3.0, 0.5, 2.0 / 3.0),
    backend: PropertyBackend | None = None,
) -> list[Variant]:
    """Build the standard variant set. All efficiencies are required inputs.

    ``t_gen_C`` is the generator-temperature list in Celsius (low values
    on purpose: datacenter heat at 30-60 C means many low-T_gen points
    will be infeasible — that is information, not an error).
    """
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    variants: list[Variant] = [
        Variant(
            "simple_stage", "simple_stage",
            lambda _te, _tc: {"eta_is": eta_is},
        )
    ]
    for n in (2, 3, 4, 5):
        variants.append(Variant(
            f"flash_N{n}", "n_stage_flash_cascade",
            lambda _te, _tc, n=n: {"eta_is": eta_is, "n_stages": float(n)},
            n_stages=n,
        ))
    t_int_out_K = intercooler_sink_K + intercooler_approach_K
    for n in (2, 3, 4):
        variants.append(Variant(
            f"intercooler_N{n}", "n_stage_intercooler",
            lambda _te, _tc, n=n: {
                "eta_is": eta_is, "n_stages": float(n),
                "T_int_out_K": t_int_out_K, "T_sink_K": intercooler_sink_K,
            },
            n_stages=n,
        ))
    variants.append(Variant(
        "ejector_expansion", "ejector_expansion",
        lambda _te, _tc: {
            "eta_is": eta_is, "eta_nozzle": eta_nozzle,
            "eta_mix": eta_mix, "eta_diffuser": eta_diffuser,
        },
    ))
    for t_gen_c in t_gen_C:
        t_gen_K = float(t_gen_c) + CELSIUS_OFFSET_K
        variants.append(Variant(
            f"steam_jet_Tgen{float(t_gen_c):g}C", "steam_jet_single",
            lambda _te, _tc, t=t_gen_K: {
                "T_gen_K": t, "eta_nozzle": eta_nozzle, "eta_mix": eta_mix,
                "eta_diffuser": eta_diffuser, "eta_pump": eta_pump,
            },
            t_gen_K=t_gen_K,
        ))
    for t_gen_c in t_gen_C:
        t_gen_K = float(t_gen_c) + CELSIUS_OFFSET_K
        for exponent in boost_p_mid_exponents:
            def _builder(te: float, tc: float, t: float = t_gen_K, e: float = float(exponent)) -> dict[str, float]:
                p_evap = props.saturation_pressure(te)
                p_cond = props.saturation_pressure(tc)
                return {
                    "eta_is": eta_is, "eta_nozzle": eta_nozzle, "eta_mix": eta_mix,
                    "eta_diffuser": eta_diffuser, "eta_pump": eta_pump,
                    "T_gen_K": t, "P_mid_Pa": p_evap * (p_cond / p_evap) ** e,
                }

            variants.append(Variant(
                f"ejector_boost_Tgen{float(t_gen_c):g}C_exp{float(exponent):.2f}",
                "ejector_boost", _builder,
                t_gen_K=t_gen_K, p_mid_exponent=float(exponent),
            ))
    return variants


__all__ = ["Variant", "default_variants"]
