"""Registre TOPOLOGIES : assemblage déclaratif des 14 cycles (règle 7).

Chaque entrée associe un identifiant de topologie à son ``CycleSpec``
(libellé, description, fonction de cycle canonique et descripteurs de
paramètres). Le paquet ``cycles`` ré-exporte ce registre sous le nom
``TOPOLOGIES`` ; l'ordre des entrées fait partie du contrat exposé par
l'API et ne doit pas changer sans régénération des fixtures.
"""

from __future__ import annotations

from r718_cycles.components.compressor_models import compressor_model_parameters
from r718_cycles.components.ejector_models import ejector_model_parameters
from r718_cycles.cycles._cycle_spec import CycleSpec
from r718_cycles.cycles._param_specs import (
    _eta_pump,
    _motive_superheat,
    _n_stages,
    _open_loop_params,
    _p_int,
    _t_gen,
    _t_int_out,
    _t_sink,
)
from r718_cycles.cycles._specs_ejector_tespy import (
    _C1_TESPY_ID,
    c1_return_pump_tespy_parameters,
    ejector_expansion_ejector_parameters,
    run_c1_return_pump_tespy_cycle,
)
from r718_cycles.cycles.ejector_boost import TOPOLOGY_ID as _BOOST_ID
from r718_cycles.cycles.ejector_boost_tespy import run_ejector_boost_tespy_cycle
from r718_cycles.cycles.ejector_expansion import TOPOLOGY_ID as _EJECTOR_EXP_ID
from r718_cycles.cycles.ejector_expansion_tespy import run_ejector_expansion_tespy_cycle
from r718_cycles.cycles.n_stage_flash import TOPOLOGY_ID as _N_FLASH_ID
from r718_cycles.cycles.n_stage_flash_tespy import run_n_stage_flash_tespy_cycle
from r718_cycles.cycles.n_stage_intercooler import TOPOLOGY_ID as _N_INTERCOOLER_ID
from r718_cycles.cycles.n_stage_intercooler_tespy import run_n_stage_intercooler_tespy_cycle
from r718_cycles.cycles.open_base import TOPOLOGY_ID as _OPEN_BASE_ID, run_open_base
from r718_cycles.cycles.open_ejector_evap import TOPOLOGY_ID as _OPEN_EJ_EVAP_ID, run_open_ejector_evap
from r718_cycles.cycles.open_ejector_evap_cond import TOPOLOGY_ID as _OPEN_EJ_EC_ID, run_open_ejector_evap_cond
from r718_cycles.cycles.open_ejector_evap_two_stage import TOPOLOGY_ID as _OPEN_EJ_2S_ID, run_open_ejector_evap_two_stage
from r718_cycles.cycles.open_ejector_expansion import TOPOLOGY_ID as _OPEN_EJ_EXP_ID, run_open_ejector_expansion
from r718_cycles.cycles.simple_stage import TOPOLOGY_ID as _SIMPLE_STAGE_ID
from r718_cycles.cycles.simple_stage_tespy import run_simple_stage_tespy_cycle
from r718_cycles.cycles.steam_jet import TOPOLOGY_ID as _STEAM_JET_ID
from r718_cycles.cycles.steam_jet_tespy import run_steam_jet_tespy_cycle
from r718_cycles.cycles.two_stage_flash import TOPOLOGY_ID as _FLASH_ID
from r718_cycles.cycles.two_stage_flash_tespy import run_two_stage_flash_tespy_cycle
from r718_cycles.cycles.two_stage_intercooler import TOPOLOGY_ID as _INTERCOOLER_ID
from r718_cycles.cycles.two_stage_intercooler_tespy import run_two_stage_intercooler_tespy_cycle
from r718_cycles.types import ParameterSpec

TOPOLOGIES: dict[str, CycleSpec] = {
    _SIMPLE_STAGE_ID: CycleSpec(
        topology_id=_SIMPLE_STAGE_ID,
        label="Single-stage vapour compression",
        description=(
            "Single-stage compression, saturated vapour evaporator outlet, "
            "saturated liquid condenser outlet, isenthalpic expansion. Solved by a TESPy network."
        ),
        run=run_simple_stage_tespy_cycle,
        parameters=compressor_model_parameters(),
    ),
    _FLASH_ID: CycleSpec(
        topology_id=_FLASH_ID,
        label="Two-stage compression, open flash-tank intercooler",
        description=(
            "Two-stage compression; stage-1 discharge desuperheated by direct "
            "contact with throttled condenser liquid in a flash tank at P_int. "
            "State points 1..8 contiguous (see module docstring). "
            "Solved by a TESPy network."
        ),
        run=run_two_stage_flash_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            _p_int(
                "Intermediate (flash-tank) pressure; must lie strictly between "
                "the saturation pressures at T_evap and T_cond. Required."
            ),
        ),
    ),
    _INTERCOOLER_ID: CycleSpec(
        topology_id=_INTERCOOLER_ID,
        label="Two-stage compression, closed intercooler",
        description=(
            "Two-stage compression; stage-1 discharge cooled at constant P_int "
            "to T_int_out_K in a heat exchanger rejecting heat to an external "
            "sink. State points 1..6 contiguous (see module docstring). Solved by a TESPy network."
        ),
        run=run_two_stage_intercooler_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            _p_int(
                "Intermediate pressure; must lie strictly between the "
                "saturation pressures at T_evap and T_cond. Required."
            ),
            _t_int_out(
                "Intercooler outlet temperature: >= Tsat(P_int) and <= "
                "stage-1 discharge temperature. Required."
            ),
            _t_sink(),
        ),
    ),
    _N_FLASH_ID: CycleSpec(
        topology_id=_N_FLASH_ID,
        label="N-stage compression, flash-tank cascade",
        description=(
            "N-stage compression with a direct-contact flash tank between "
            "every pair of stages. State points 1..4N contiguous with stable "
            "role ids (see module docstring). Solved by a TESPy network."
        ),
        run=run_n_stage_flash_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            _n_stages(
                "Number of compression stages (integer >= 1). Intermediate "
                "pressures default to equal ratios; override with all of "
                "P_int_1_Pa..P_int_{N-1}_Pa."
            ),
        ),
    ),
    _N_INTERCOOLER_ID: CycleSpec(
        topology_id=_N_INTERCOOLER_ID,
        label="N-stage compression, intercooler cascade",
        description=(
            "N-stage compression with a closed intercooler after every stage "
            "except the last, single mass flow. State points 1..2N+2 "
            "contiguous with stable role ids (see module docstring). "
            "Solved by a TESPy network."
        ),
        run=run_n_stage_intercooler_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            _n_stages(
                "Number of compression stages (integer >= 1). Intermediate "
                "pressures default to equal ratios; override with all of "
                "P_int_1_Pa..P_int_{N-1}_Pa. T_int_out_K is ignored when "
                "n_stages = 1."
            ),
            _t_int_out(
                "Outlet temperature of every intercooler: >= Tsat(P_k) and "
                "<= stage discharge temperature per stage. Required; "
                "ignored when n_stages = 1."
            ),
            _t_sink(),
        ),
    ),
    _STEAM_JET_ID: CycleSpec(
        topology_id=_STEAM_JET_ID,
        label="Steam-jet ejector (thermal, single ejector)",
        description=(
            "Thermally driven single-ejector cycle: generator motive vapour "
            "entrains evaporator vapour (HEM ejector model), discharge to the "
            "condenser; condensate splits between pump-to-generator and "
            "expansion valve. State points 1..8 with stable role ids "
            "(see module docstring)."
        ),
        run=run_steam_jet_tespy_cycle,
        parameters=(
            _t_gen(),
            *ejector_model_parameters(),
            _eta_pump(),
            _motive_superheat(),
        ),
    ),
    _EJECTOR_EXP_ID: CycleSpec(
        topology_id=_EJECTOR_EXP_ID,
        label="Ejector expansion cycle (ejector as expansion device)",
        description=(
            "Condenser liquid expands through an ejector nozzle, entrains "
            "evaporator vapour, and the two-phase mixture is separated at "
            "the lifted pressure P_d; vapour is compressed to the condenser. "
            "Selectable ejector solved in the C1 V1 TESPy network: HEM 1D "
            "constant-pressure or Elbel 0D (Elbel0DEjector); motive pump at "
            "pr=1+1e-6, a numerical no-op absent from the house cycle."
        ),
        run=run_ejector_expansion_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            *ejector_expansion_ejector_parameters(),
        ),
    ),
    _C1_TESPY_ID: CycleSpec(
        topology_id=_C1_TESPY_ID,
        label="C1 TESPy V2 pre-compression cycle (return pump to condenser)",
        description=(
            "TESPy V2 R718 pre-compression cycle with separator, vapour compressor, "
            "return liquid pump to condenser and motive pump on condensed liquid. "
            "Selectable TESPy ejector: Elbel 0D (Elbel0DEjector) or HEM 1D "
            "constant-pressure. State points 1..12 contiguous."
        ),
        run=run_c1_return_pump_tespy_cycle,
        parameters=c1_return_pump_tespy_parameters(),
    ),
    _BOOST_ID: CycleSpec(
        topology_id=_BOOST_ID,
        label="Ejector boost hybrid (compressor + ejector)",
        description=(
            "Generator-driven ejector raises evaporator vapour to P_mid; a "
            "compressor takes the mixed stream to P_cond. COP counts electric "
            "power only (cop_basis='hybrid'). State points 1..9 with stable "
            "role ids (see module docstring)."
        ),
        run=run_ejector_boost_tespy_cycle,
        parameters=(
            *compressor_model_parameters(),
            *ejector_model_parameters(),
            _eta_pump(),
            _t_gen(),
            ParameterSpec(
                name="P_mid_Pa",
                unit="Pa",
                minimum=None,
                maximum=None,
                description=(
                    "Compressor suction (ejector discharge) pressure; strictly "
                    "between P_evap and P_cond. Required."
                ),
                default=None,
            ),
            _motive_superheat(),
        ),
    ),
    _OPEN_BASE_ID: CycleSpec(
        topology_id=_OPEN_BASE_ID,
        label="Open direct-contact cycle (SERENADE fig. 7)",
        description=(
            "Open direct-contact R718 cycle: cold and hot water loops are the "
            "refrigerant itself (no heat-exchanger wall), two loop pumps, "
            "one-stage compressor, condensate return valve. Reports COP cycle "
            "and COP machine (cop_basis='electric')."
        ),
        run=run_open_base,
        parameters=(*compressor_model_parameters(), *_open_loop_params()),
    ),
    _OPEN_EJ_EVAP_ID: CycleSpec(
        topology_id=_OPEN_EJ_EVAP_ID,
        label="Open cycle with evaporator ejector (SERENADE fig. 10)",
        description=(
            "Open direct-contact R718 cycle with a liquid-driven two-phase "
            "ejector on the evaporator side: pressurized cold-loop water "
            "entrains sep2 vapor and pre-compresses it to sep1 before the "
            "single-stage compressor. Reports COP cycle and COP machine."
        ),
        run=run_open_ejector_evap,
        parameters=(
            *compressor_model_parameters(),
            *ejector_model_parameters(),
            *_open_loop_params(),
        ),
    ),
    _OPEN_EJ_2S_ID: CycleSpec(
        topology_id=_OPEN_EJ_2S_ID,
        label="Open cycle with evap ejector + 2-stage intercooler (SERENADE fig. 12)",
        description=(
            "SERENADE retained configuration (fig. 12): evaporator-side "
            "two-phase ejector pre-compressing sep2 vapor to sep1, followed "
            "by two-stage compression with closed intercooler to the direct-contact "
            "condenser. Reports COP cycle and COP machine."
        ),
        run=run_open_ejector_evap_two_stage,
        parameters=(
            *compressor_model_parameters(),
            *ejector_model_parameters(),
            _p_int("Intermediate pressure between ejector sep1 (P_d) and P_cond. Required."),
            _t_int_out("Intercooler outlet temperature in [Tsat(P_int), T10]. Required."),
            _t_sink(),
            *_open_loop_params(),
        ),
    ),
    _OPEN_EJ_EC_ID: CycleSpec(
        topology_id=_OPEN_EJ_EC_ID,
        label="Open cycle with evap & cond ejectors (SERENADE fig. 11)",
        description="Open direct-contact R718 cycle with two-phase ejectors on both evaporator and condenser sides. Reports COP cycle and COP machine.",
        run=run_open_ejector_evap_cond,
        parameters=(*compressor_model_parameters(), *ejector_model_parameters(), *_open_loop_params()),
    ),
    _OPEN_EJ_EXP_ID: CycleSpec(
        topology_id=_OPEN_EJ_EXP_ID,
        label="Open cycle with ejector expansion (SERENADE fig. 13)",
        description="Open direct-contact R718 cycle with an ejector replacing the condensate expansion valve. Reports COP cycle and COP machine.",
        run=run_open_ejector_expansion,
        parameters=(*compressor_model_parameters(), *ejector_model_parameters(), *_open_loop_params()),
    ),
}

__all__ = ["TOPOLOGIES"]
