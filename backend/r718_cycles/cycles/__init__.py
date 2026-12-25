"""Topologies de cycles et registre TOPOLOGIES (règle 7).

Chaque cycle est une fonction de signature canonique
``run(conditions, params) -> Result`` ; ajouter un cycle revient à ajouter
une entrée ``CycleSpec`` ici — l'API et le frontend ne changent jamais.
Les points d'état de chaque cycle sont numérotés de façon contiguë à partir
de 1, avec des rôles stables (règle 11) ; l'ordre de boucle est documenté
dans la docstring de module de chaque cycle.
"""

from __future__ import annotations

from r718_cycles.cycles._cycle_spec import CycleFn, CycleSpec
from r718_cycles.cycles._specs_ejector_tespy import run_c1_return_pump_tespy_cycle
from r718_cycles.cycles._topologies import TOPOLOGIES
from r718_cycles.cycles.ejector_boost import run_ejector_boost
from r718_cycles.cycles.ejector_boost_tespy import run_ejector_boost_tespy_cycle
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles.ejector_expansion_tespy import run_ejector_expansion_tespy_cycle
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash
from r718_cycles.cycles.n_stage_flash_tespy import run_n_stage_flash_tespy_cycle
from r718_cycles.cycles.n_stage_intercooler import run_n_stage_intercooler
from r718_cycles.cycles.n_stage_intercooler_tespy import run_n_stage_intercooler_tespy_cycle
from r718_cycles.cycles.open_base import run_open_base
from r718_cycles.cycles.open_ejector_evap import run_open_ejector_evap
from r718_cycles.cycles.open_ejector_evap_cond import run_open_ejector_evap_cond
from r718_cycles.cycles.open_ejector_evap_two_stage import run_open_ejector_evap_two_stage
from r718_cycles.cycles.open_ejector_expansion import run_open_ejector_expansion
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.simple_stage_tespy import run_simple_stage_tespy_cycle
from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.cycles.steam_jet_tespy import run_steam_jet_tespy_cycle
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash
from r718_cycles.cycles.two_stage_flash_tespy import run_two_stage_flash_tespy_cycle
from r718_cycles.cycles.two_stage_intercooler import run_two_stage_intercooler
from r718_cycles.cycles.two_stage_intercooler_tespy import run_two_stage_intercooler_tespy_cycle

__all__ = [
    "TOPOLOGIES",
    "CycleFn",
    "CycleSpec",
    "run_c1_return_pump_tespy_cycle",
    "run_ejector_boost",
    "run_ejector_boost_tespy_cycle",
    "run_ejector_expansion",
    "run_ejector_expansion_tespy_cycle",
    "run_n_stage_flash",
    "run_n_stage_flash_tespy_cycle",
    "run_n_stage_intercooler",
    "run_n_stage_intercooler_tespy_cycle",
    "run_open_base",
    "run_open_ejector_evap",
    "run_open_ejector_evap_cond",
    "run_open_ejector_evap_two_stage",
    "run_open_ejector_expansion",
    "run_simple_stage",
    "run_simple_stage_tespy_cycle",
    "run_steam_jet",
    "run_steam_jet_tespy_cycle",
    "run_two_stage_flash",
    "run_two_stage_flash_tespy_cycle",
    "run_two_stage_intercooler",
    "run_two_stage_intercooler_tespy_cycle",
]
