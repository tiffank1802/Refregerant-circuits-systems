"""Fabriques privées de ``ParameterSpec`` partagées par le registre.

Centralise les descripteurs de paramètres réutilisés par plusieurs
topologies (pressions et températures intermédiaires, rendements de
pompe, paramètres des boucles ouvertes) afin que le registre
``_topologies.py`` reste un simple assemblage déclaratif.
"""

from __future__ import annotations

from r718_cycles.types import ParameterSpec

def _p_int(desc: str) -> ParameterSpec: return ParameterSpec("P_int_Pa", "Pa", None, None, desc, default=None)
def _n_stages(desc: str) -> ParameterSpec: return ParameterSpec("n_stages", "count", 1.0, None, desc, default=None)
def _t_int_out(desc: str) -> ParameterSpec: return ParameterSpec("T_int_out_K", "K", None, None, desc, default=None)
def _t_sink() -> ParameterSpec: return ParameterSpec("T_sink_K", "K", None, None, "Optional external heat-sink temperature; a warning is reported if T_int_out_K is colder than the sink.", default=None)
def _t_gen() -> ParameterSpec: return ParameterSpec("T_gen_K", "K", None, None, "Generator (motive vapour saturation) temperature. Required.", default=None)
def _eta_pump() -> ParameterSpec: return ParameterSpec("eta_pump", "dimensionless", 0.0, 1.0, "Condensate pump efficiency. Required. # TODO: verify source", default=None)
def _motive_superheat() -> ParameterSpec: return ParameterSpec("motive_superheat_K", "K", 0.0, None, "Superheat of motive vapour above saturation at T_gen; 0 (default) means saturated vapour.", default=0.0)


def _open_loop_params() -> tuple[ParameterSpec, ...]:
    return (
        ParameterSpec("T_cold_return_K", "K", None, None, "Cold water loop return temperature from cooling load (> T_evap). Required.", None),
        ParameterSpec("T_hot_return_K", "K", None, None, "Hot water loop return temperature from heat sink (< T_cond). Required.", None),
        ParameterSpec("P_cold_loop_Pa", "Pa", None, None, "Cold water loop operating pressure (> P_evap). Required. # TODO: verify source", None),
        ParameterSpec("P_hot_loop_Pa", "Pa", None, None, "Hot water loop operating pressure (> P_cond). Required. # TODO: verify source", None),
        ParameterSpec("eta_pump_cold", "dimensionless", 0.0, 1.0, "Cold water loop pump efficiency. Required. # TODO: verify source", None),
        ParameterSpec("eta_pump_hot", "dimensionless", 0.0, 1.0, "Hot water loop pump efficiency. Required. # TODO: verify source", None),
    )

__all__ = [
    "_eta_pump",
    "_motive_superheat",
    "_n_stages",
    "_open_loop_params",
    "_p_int",
    "_t_gen",
    "_t_int_out",
    "_t_sink",
]
