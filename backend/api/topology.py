"""Construction des TopologySpec depuis le registre physique (couche api)."""

from __future__ import annotations

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import ParameterSpec as CycleParameterSpec

from api.schemas import (
    DynamicParameterSpecOut,
    ParameterSpecOut,
    TopologySpecOut,
)

# Famille cop_basis par topologie (contrat : family == Result.cop_basis).
# Chaque topologie enregistrée doit avoir une entrée explicite (testé).
FAMILY_BY_TOPOLOGY: dict[str, str] = {
    "simple_stage": "electric",
    "two_stage_flash_tank": "electric",
    "two_stage_intercooler": "electric",
    "n_stage_flash_cascade": "electric",
    "n_stage_intercooler": "electric",
    "ejector_expansion": "electric",
    "c1_return_pump_tespy": "electric",
    "steam_jet_single": "thermal",
    "ejector_boost": "hybrid",
    "open_base": "electric",
    "open_ejector_evap": "electric",
    "open_ejector_evap_cond": "electric",
    "open_ejector_evap_two_stage": "electric",
    "open_ejector_expansion": "electric",
}

# (libellé, groupe, illustrative) par nom de paramètre.
_PARAM_META: dict[str, tuple[str, str, bool]] = {
    "eta_is": ("Isentropic efficiency", "compressor", True),
    "eta_nozzle": ("Nozzle efficiency", "ejector", True),
    "eta_mix": ("Mixing efficiency", "ejector", True),
    "eta_diffuser": ("Diffuser efficiency", "ejector", True),
    "eta_elbel": ("Elbel 0D efficiency", "ejector", True),
    "pump_pr": ("Motive pump pressure ratio", "pump", True),
    "pump_eta_s": ("Motive pump isentropic efficiency", "pump", True),
    "return_pump_eta_s": ("Return pump isentropic efficiency", "pump", True),
    "discharge_to_evap_pressure_ratio": ("Discharge-to-evaporator pressure ratio", "ejector", False),
    "eta_pump": ("Pump efficiency", "pump", True),
    "T_gen_K": ("Generator temperature", "generator", False),
    "motive_superheat_K": ("Motive superheat", "generator", False),
    "T_int_out_K": ("Intercooler outlet temperature", "heat_exchanger", False),
    "T_sink_K": ("Heat sink temperature", "heat_exchanger", False),
    "P_int_Pa": ("Intermediate pressure", "cycle", False),
    "P_mid_Pa": ("Intermediate (compressor suction) pressure", "cycle", False),
    "n_stages": ("Number of stages", "cycle", False),
    "compressor_model": ("Compressor model", "compressor", False),
    "ejector_model": ("Ejector model", "ejector", False),
    "T_cold_return_K": ("Cold loop return temperature", "heat_exchanger", False),
    "T_hot_return_K": ("Hot loop return temperature", "heat_exchanger", False),
    "P_cold_loop_Pa": ("Cold loop pressure", "pump", True),
    "P_hot_loop_Pa": ("Hot loop pressure", "pump", True),
    "eta_pump_cold": ("Cold loop pump efficiency", "pump", True),
    "eta_pump_hot": ("Hot loop pump efficiency", "pump", True),
}

# Paramètres optionnels bien que leur défaut de registre soit None.
_OPTIONAL_PARAMS: set[tuple[str, str]] = {
    ("two_stage_intercooler", "T_sink_K"),
    ("n_stage_intercooler", "T_sink_K"),
    ("steam_jet_single", "motive_superheat_K"),
    ("ejector_boost", "motive_superheat_K"),
    ("open_ejector_evap_two_stage", "T_sink_K"),
}

_CASCADE_TOPOLOGIES = {"n_stage_flash_cascade", "n_stage_intercooler"}


def _parameter_out(topology_id: str, spec: CycleParameterSpec) -> ParameterSpecOut:
    label, group, illustrative = _PARAM_META.get(
        spec.name, (spec.name.replace("_", " ").title(), "cycle", False)
    )
    optional = (topology_id, spec.name) in _OPTIONAL_PARAMS or spec.default is not None
    description = spec.description
    if illustrative and "TODO: verify source" not in description:
        description = f"{description} TODO: verify source"
    return ParameterSpecOut(
        name=spec.name,
        label=label,
        unit=spec.unit,
        kind="int" if (spec.name == "n_stages" or spec.choices is not None) else "float",
        required=not optional,
        default=spec.default,
        min=spec.minimum,
        max=spec.maximum,
        description=description,
        illustrative=illustrative,
        source=None,
        group=group,  # type: ignore[arg-type]
        depends_on=spec.depends_on,
        active_values=list(spec.active_values) if spec.active_values is not None else None,
        choices=list(spec.choices) if spec.choices is not None else None,
    )


def build_topology_spec(topology_id: str) -> TopologySpecOut:
    """Construit la TopologySpec d'une topologie enregistrée.

Rôle :
    À utiliser côté API pour exposer les métadonnées d'une topologie
    au client (paramètres, défauts, bornes, groupe illustrative). La
    conversion lit uniquement le registre physique : aucun preset
    n'est lu et aucun cycle n'est calculé.
Entrées (unités) :
    ``topology_id`` (str, clé du registre TOPOLOGIES).

Sorties (unités) :
    ``TopologySpecOut`` : id, libellé, description, family, paramètres
    (unités du contrat, défauts et bornes du registre), paramètres
    dynamiques des cascades, conditions utilisées.

Équations :
    Aucune équation : conversion des métadonnées du registre.

Hypothèses :
    Les efficacités et facteurs sans source sont marqués illustrative
    avec source null (règle 12) ; seul un défaut définitoire est permis.

Limites :
    Ne lit aucun preset et ne calcule aucun cycle.

Statuts :
    ``ValueError`` si la topologie est inconnue ou sans entrée de famille
    (erreur de programmation : toute topologie doit être déclarée).

Références :
    TODO: à compléter après vérification des sources.
"""
    try:
        cycle_spec = TOPOLOGIES[topology_id]
    except KeyError:
        raise ValueError(f"unknown topology {topology_id!r}") from None
    if topology_id not in FAMILY_BY_TOPOLOGY:
        raise ValueError(f"no family entry for topology {topology_id!r}")
    dynamic: list[DynamicParameterSpecOut] = []
    if topology_id in _CASCADE_TOPOLOGIES:
        dynamic = [DynamicParameterSpecOut(
            pattern="P_int_{k}_Pa",
            index_from=1,
            index_to_expr="n_stages-1",
            unit="Pa",
            description=(
                "Optional intermediate pressures P_int_1_Pa..P_int_{N-1}_Pa; "
                "all N-1 must be given together, strictly increasing and "
                "inside (P_evap, P_cond), otherwise equal ratios are used."
            ),
            optional=True,
        )]
    return TopologySpecOut(
        id=topology_id,
        label=cycle_spec.label,
        description=cycle_spec.description,
        family=FAMILY_BY_TOPOLOGY[topology_id],  # type: ignore[arg-type]
        parameters=[_parameter_out(topology_id, p) for p in cycle_spec.parameters],
        dynamic_parameters=dynamic,
        conditions_used=["T_evap_K", "T_cond_K", "Q_evap_W"],
    )


__all__ = ["FAMILY_BY_TOPOLOGY", "build_topology_spec"]
