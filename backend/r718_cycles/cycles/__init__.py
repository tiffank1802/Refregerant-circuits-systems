"""Topologies de cycles et registre TOPOLOGIES (règle 7).

Chaque cycle est une fonction de signature canonique
``run(conditions, params) -> Result`` ; ajouter un cycle revient à ajouter
une entrée ``CycleSpec`` ici — l'API et le frontend ne changent jamais.
Les points d'état de chaque cycle sont numérotés de façon contiguë à partir
de 1, avec des rôles stables (règle 11) ; l'ordre de boucle est documenté
dans la docstring de module de chaque cycle.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from r718_cycles.cycles.n_stage_flash import TOPOLOGY_ID as _N_FLASH_ID
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash
from r718_cycles.cycles.n_stage_intercooler import TOPOLOGY_ID as _N_INTERCOOLER_ID
from r718_cycles.cycles.n_stage_intercooler import run_n_stage_intercooler
from r718_cycles.cycles.ejector_expansion import TOPOLOGY_ID as _EJECTOR_EXP_ID
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles.ejector_boost import TOPOLOGY_ID as _BOOST_ID
from r718_cycles.cycles.ejector_boost import run_ejector_boost
from r718_cycles.cycles.simple_stage import TOPOLOGY_ID as _SIMPLE_STAGE_ID
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.steam_jet import TOPOLOGY_ID as _STEAM_JET_ID
from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.cycles.two_stage_flash import TOPOLOGY_ID as _FLASH_ID
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash
from r718_cycles.cycles.two_stage_intercooler import TOPOLOGY_ID as _INTERCOOLER_ID
from r718_cycles.cycles.two_stage_intercooler import run_two_stage_intercooler
from r718_cycles.types import Conditions, ParameterSpec, Result

CycleFn = Callable[[Conditions, Mapping[str, float]], Result]


@dataclass(frozen=True)
class CycleSpec:
    """Enregistrement d'une topologie dans le registre TOPOLOGIES.

    Rôle :
        À utiliser pour déclarer une topologie dans le registre TOPOLOGIES : identité, fonction de cycle et métadonnées des paramètres en un seul enregistrement. L'API et le frontend lisent ce registre sans jamais être modifiés lors de l'ajout d'un cycle (règle 7).

    Entrées (unités) :
        ``topology_id`` (str) ; ``label`` (str) ; ``description`` (str) ; ``run`` (callable Conditions, params -> Result) ; ``parameters`` (tuple de ParameterSpec : noms, unités SI, défauts éventuels et bornes).

    Sorties (unités) :
        Même objet immuable (dataclass frozen), stocké dans ``TOPOLOGIES`` sous la clé ``topology_id``.

    Équations :
        Aucune : donnée déclarative du registre.

    Hypothèses :
        Chaque fonction de cycle suit la signature canonique et renvoie un Result avec statut ; les paramètres sans défaut sont requis (pas de valeur de littérature inventée).

    Limites :
        Le registre est l'unique endroit où une topologie se déclare ; un CycleSpec incomplet serait détecté par les tests de contrat.

    Statuts :
        Aucun statut propre : la construction est totale pour des champs valides.

    Références :
        TODO: à compléter après vérification des sources.
    """

    topology_id: str
    label: str
    description: str
    run: CycleFn
    parameters: tuple[ParameterSpec, ...]


TOPOLOGIES: dict[str, CycleSpec] = {
    _SIMPLE_STAGE_ID: CycleSpec(
        topology_id=_SIMPLE_STAGE_ID,
        label="Single-stage vapour compression",
        description=(
            "Single-stage compression, saturated vapour evaporator outlet, "
            "saturated liquid condenser outlet, isenthalpic expansion."
        ),
        run=run_simple_stage,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Compressor constant isentropic efficiency. Required — "
                    "no default is assumed (see AGENTS.md Rule #3)."
                    # TODO: verify source (replace with a cited value if one is adopted)
                ),
                default=None,
            ),
        ),
    ),
    _FLASH_ID: CycleSpec(
        topology_id=_FLASH_ID,
        label="Two-stage compression, open flash-tank intercooler",
        description=(
            "Two-stage compression; stage-1 discharge desuperheated by direct "
            "contact with throttled condenser liquid in a flash tank at P_int. "
            "State points 1..8 contiguous (see module docstring)."
        ),
        run=run_two_stage_flash,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Constant isentropic efficiency of both compressor stages. Required."
                    " # TODO: verify source"
                ),
                default=None,
            ),
            ParameterSpec(
                name="P_int_Pa",
                unit="Pa",
                minimum=None,
                maximum=None,
                description=(
                    "Intermediate (flash-tank) pressure; must lie strictly "
                    "between the saturation pressures at T_evap and T_cond. Required."
                ),
                default=None,
            ),
        ),
    ),
    _INTERCOOLER_ID: CycleSpec(
        topology_id=_INTERCOOLER_ID,
        label="Two-stage compression, closed intercooler",
        description=(
            "Two-stage compression; stage-1 discharge cooled at constant P_int "
            "to T_int_out_K in a heat exchanger rejecting heat to an external "
            "sink. State points 1..6 contiguous (see module docstring)."
        ),
        run=run_two_stage_intercooler,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Constant isentropic efficiency of both compressor stages. Required."
                    " # TODO: verify source"
                ),
                default=None,
            ),
            ParameterSpec(
                name="P_int_Pa",
                unit="Pa",
                minimum=None,
                maximum=None,
                description=(
                    "Intermediate pressure; must lie strictly between the "
                    "saturation pressures at T_evap and T_cond. Required."
                ),
                default=None,
            ),
            ParameterSpec(
                name="T_int_out_K",
                unit="K",
                minimum=None,
                maximum=None,
                description=(
                    "Intercooler outlet temperature: >= Tsat(P_int) and <= "
                    "stage-1 discharge temperature. Required."
                ),
                default=None,
            ),
            ParameterSpec(
                name="T_sink_K",
                unit="K",
                minimum=None,
                maximum=None,
                description=(
                    "Optional external heat-sink temperature; a warning is "
                    "reported if T_int_out_K is colder than the sink."
                ),
                default=None,
            ),
        ),
    ),
    _N_FLASH_ID: CycleSpec(
        topology_id=_N_FLASH_ID,
        label="N-stage compression, flash-tank cascade",
        description=(
            "N-stage compression with a direct-contact flash tank between "
            "every pair of stages. State points 1..4N contiguous with stable "
            "role ids (see module docstring)."
        ),
        run=run_n_stage_flash,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Constant isentropic efficiency of all stages. Required."
                    " # TODO: verify source"
                ),
                default=None,
            ),
            ParameterSpec(
                name="n_stages",
                unit="count",
                minimum=1.0,
                maximum=None,
                description=(
                    "Number of compression stages (integer >= 1). Intermediate "
                    "pressures default to equal ratios; override with all of "
                    "P_int_1_Pa..P_int_{N-1}_Pa."
                ),
                default=None,
            ),
        ),
    ),
    _N_INTERCOOLER_ID: CycleSpec(
        topology_id=_N_INTERCOOLER_ID,
        label="N-stage compression, intercooler cascade",
        description=(
            "N-stage compression with a closed intercooler after every stage "
            "except the last, single mass flow. State points 1..2N+2 "
            "contiguous with stable role ids (see module docstring)."
        ),
        run=run_n_stage_intercooler,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Constant isentropic efficiency of all stages. Required."
                    " # TODO: verify source"
                ),
                default=None,
            ),
            ParameterSpec(
                name="n_stages",
                unit="count",
                minimum=1.0,
                maximum=None,
                description=(
                    "Number of compression stages (integer >= 1). Intermediate "
                    "pressures default to equal ratios; override with all of "
                    "P_int_1_Pa..P_int_{N-1}_Pa. T_int_out_K is ignored when "
                    "n_stages = 1."
                ),
                default=None,
            ),
            ParameterSpec(
                name="T_int_out_K",
                unit="K",
                minimum=None,
                maximum=None,
                description=(
                    "Outlet temperature of every intercooler: >= Tsat(P_k) and "
                    "<= stage discharge temperature per stage. Required; "
                    "ignored when n_stages = 1."
                ),
                default=None,
            ),
            ParameterSpec(
                name="T_sink_K",
                unit="K",
                minimum=None,
                maximum=None,
                description=(
                    "Optional external heat-sink temperature; a warning is "
                    "reported if T_int_out_K is colder than the sink."
                ),
                default=None,
            ),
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
        run=run_steam_jet,
        parameters=(
            ParameterSpec(
                name="T_gen_K",
                unit="K",
                minimum=None,
                maximum=None,
                description="Generator (motive vapour saturation) temperature. Required.",
                default=None,
            ),
            ParameterSpec(
                name="eta_nozzle",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Motive nozzle efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_mix",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Mixing (momentum) efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_diffuser",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Diffuser efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_pump",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Condensate pump efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="motive_superheat_K",
                unit="K",
                minimum=0.0,
                maximum=None,
                description=(
                    "Superheat of motive vapour above saturation at T_gen; "
                    "0 (default) means saturated vapour."
                ),
                default=0.0,
            ),
        ),
    ),
    _EJECTOR_EXP_ID: CycleSpec(
        topology_id=_EJECTOR_EXP_ID,
        label="Ejector expansion cycle (ejector as expansion device)",
        description=(
            "Condenser liquid expands through an ejector nozzle, entrains "
            "evaporator vapour, and the two-phase mixture is separated at "
            "the lifted pressure P_d; vapour is compressed to the condenser. "
            "State points 1..9 with stable role ids (see module docstring)."
        ),
        run=run_ejector_expansion,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Compressor isentropic efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_nozzle",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Ejector motive nozzle efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_mix",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Ejector mixing efficiency. Required. # TODO: verify source",
                default=None,
            ),
            ParameterSpec(
                name="eta_diffuser",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description="Ejector diffuser efficiency. Required. # TODO: verify source",
                default=None,
            ),
        ),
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
        run=run_ejector_boost,
        parameters=(
            ParameterSpec(name="eta_is", unit="dimensionless", minimum=0.0, maximum=1.0,
                          description="Compressor isentropic efficiency. Required. # TODO: verify source", default=None),
            ParameterSpec(name="eta_nozzle", unit="dimensionless", minimum=0.0, maximum=1.0,
                          description="Ejector motive nozzle efficiency. Required. # TODO: verify source", default=None),
            ParameterSpec(name="eta_mix", unit="dimensionless", minimum=0.0, maximum=1.0,
                          description="Ejector mixing efficiency. Required. # TODO: verify source", default=None),
            ParameterSpec(name="eta_diffuser", unit="dimensionless", minimum=0.0, maximum=1.0,
                          description="Ejector diffuser efficiency. Required. # TODO: verify source", default=None),
            ParameterSpec(name="eta_pump", unit="dimensionless", minimum=0.0, maximum=1.0,
                          description="Condensate pump efficiency. Required. # TODO: verify source", default=None),
            ParameterSpec(name="T_gen_K", unit="K", minimum=None, maximum=None,
                          description="Generator (motive vapour saturation) temperature. Required.", default=None),
            ParameterSpec(name="P_mid_Pa", unit="Pa", minimum=None, maximum=None,
                          description="Compressor suction (ejector discharge) pressure; strictly between P_evap and P_cond. Required.", default=None),
            ParameterSpec(name="motive_superheat_K", unit="K", minimum=0.0, maximum=None,
                          description="Motive superheat above saturation at T_gen; 0 (default) means saturated.", default=0.0),
        ),
    ),
}

__all__ = [
    "TOPOLOGIES",
    "CycleFn",
    "CycleSpec",
    "run_ejector_boost",
    "run_ejector_expansion",
    "run_n_stage_flash",
    "run_n_stage_intercooler",
    "run_simple_stage",
    "run_steam_jet",
    "run_two_stage_flash",
    "run_two_stage_intercooler",
]
