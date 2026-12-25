"""Helpers de sérialisation purs : Result/critères/graphe physique -> contrat v1.0.

Aucune physique n'est recalculée ici. Les débits massiques par point d'état
se déduisent des débits nommés du Result et des rôles (null aux points de
branchement : ``cond_outlet`` des cycles à jet de vapeur et boost, où le
condensat se divise) ; les débits des arêtes se résolvent depuis la clé de
référence portée par l'arête centrale. Les nombres non finis deviennent null.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from r718_cycles.criteria.core import CriteriaResult
from r718_cycles.criteria.stage_map import stage_specs_for
from r718_cycles.graphs import Graph
from r718_cycles.types import Conditions, Result, StatePoint

from api.schemas import (
    CriteriaResultOut,
    EdgeOut,
    FlowsOut,
    GraphOut,
    NodeOut,
    PositionOut,
    ResultOut,
    StatePointOut,
)
from api.topology import FAMILY_BY_TOPOLOGY, build_topology_spec

__all__ = [
    "FAMILY_BY_TOPOLOGY",
    "build_topology_spec",
    "criteria_to_json",
    "graph_to_json",
    "result_to_json",
    "topology_to_json",
]

# Rôles dont le débit est ambigu à une jonction (documenté dans le contrat).
BRANCH_ROLES: dict[str, frozenset[str]] = {
    "steam_jet_single": frozenset({"cond_outlet"}),
    "ejector_boost": frozenset({"cond_outlet"}),
    "open_base": frozenset({"cond_outlet"}),
    "open_ejector_evap": frozenset({"cond_outlet"}),
    "open_ejector_evap_cond": frozenset({"cond_outlet"}),
    "open_ejector_evap_two_stage": frozenset({"cond_outlet"}),
    "open_ejector_expansion": frozenset({"cond_outlet"}),
}

_TWO_FLASH_FLOW = {
    "evap_outlet": "evaporator", "comp1_discharge": "evaporator",
    "tank1_liquid_out": "evaporator", "evap_inlet": "evaporator",
    "cond_outlet": "condenser", "tank1_inlet": "condenser",
    "tank1_vapor_out": "condenser", "comp2_discharge": "condenser",
}
_STEAM_FLOW = {
    "generator_outlet": "motive", "nozzle_exit": "motive", "pump_outlet": "motive",
    "evap_outlet": "suction", "evap_inlet": "suction",
    "mixing_section": "condenser", "ejector_outlet": "condenser",
}
_EJECTOR_EXP_FLOW = {
    "evap_outlet": "suction", "sep_liquid_out": "suction", "evap_inlet": "suction",
    "cond_outlet": "motive", "nozzle_exit": "motive",
    "sep_vapor_out": "motive", "comp_discharge": "motive",
}
_BOOST_FLOW = {
    "evap_outlet": "suction", "evap_inlet": "suction",
    "gen_outlet": "motive", "nozzle_exit": "motive", "pump_outlet": "motive",
    "mixing_section": "compressor", "ejector_outlet": "compressor",
    "comp_discharge": "compressor",
}
_OPEN_BASE_FLOW = {
    "evap_outlet": "vapor", "comp1_discharge": "vapor",
    "evap_liquid_out": "cold_loop", "cold_pump_outlet": "cold_loop",
    "cold_load_outlet": "cold_loop", "evap_inlet": "cold_loop",
    "hot_pump_outlet": "hot_loop", "hot_sink_outlet": "hot_loop",
    "cond_inlet": "hot_loop", "makeup_inlet": "makeup",
}
_OPEN_EJ_EVAP_FLOW = {
    "evap_outlet": "suction", "evap_liquid_out": "cold_loop",
    "cold_pump_outlet": "cold_loop", "cold_load_outlet": "cold_loop",
    "nozzle_exit": "cold_loop", "mixing_section": "ejector_total",
    "ejector_outlet": "ejector_total", "sep1_vapor_out": "vapor",
    "comp1_discharge": "vapor", "intercooler1_outlet": "vapor",
    "comp2_discharge": "vapor", "sep1_liquid_out": "sep1_liquid",
    "sep1_return_inlet": "sep1_liquid", "hot_pump_outlet": "hot_loop",
    "hot_sink_outlet": "hot_loop", "cond_inlet": "hot_loop",
    "cond_ejector_outlet": "vapor", "cond_pump_outlet": "hot_loop",
    "makeup_inlet": "makeup",
}
_OPEN_EJ_EXP_FLOW = {
    "evap_outlet": "vapor", "comp1_discharge": "motive",
    "evap_liquid_out": "cold_loop", "cold_pump_outlet": "cold_loop",
    "cold_load_outlet": "cold_loop", "evap_inlet": "cold_loop",
    "hot_pump_outlet": "hot_loop", "hot_sink_outlet": "hot_loop",
    "cond_inlet": "hot_loop", "nozzle_exit": "motive",
    "mixing_section": "motive", "ejector_outlet": "motive",
    "sep_vapor_out": "motive", "sep_liquid_out": "vapor",
}
_C1_TESPY_FLOW = {
    "evap_outlet": "suction", "evap_inlet": "suction", "evap_feed": "suction",
    "ejector_motive_in": "motive", "motive_pump_in": "motive",
    "ejector_outlet": "ejector_total", "cond_inlet": "condenser", "cond_outlet": "condenser",
    "sep_vapor_out": "compressor", "comp_discharge": "compressor",
    "sep_liquid_out": "return_liquid", "return_pump_out": "return_liquid",
}
_TANK_INLET_RE = re.compile(r"^tank(\d+)_inlet$")
_TANK_LIQUID_RE = re.compile(r"^tank(\d+)_liquid_out$")
_TANK_VAPOR_RE = re.compile(r"^tank(\d+)_vapor_out$")
_COMP_RE = re.compile(r"^comp(\d+)_discharge$")


def _clean(value: float | None) -> float | None:
    """Convertit en float fini, sinon None (jamais NaN/Infini en JSON)."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _flow(result: Result, key: str) -> float | None:
    """Lit un débit nommé du Result, converti en float fini ou None."""
    return _clean(result.mass_flows_kg_per_s.get(key))


def _state_mass_flow(result: Result, sp: StatePoint) -> float | None:
    """Débit massique de l'écoulement à cet état (None aux branchements)."""
    if sp.role in BRANCH_ROLES.get(result.topology_id, frozenset()):
        return None
    tid, role = result.topology_id, sp.role
    if tid in ("simple_stage", "two_stage_intercooler"):
        return _flow(result, "evaporator")
    if tid == "two_stage_flash_tank":
        key = _TWO_FLASH_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "steam_jet_single":
        key = _STEAM_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "ejector_expansion":
        if role in ("mixing_section", "ejector_outlet"):
            motive, suction = _flow(result, "motive"), _flow(result, "suction")
            return motive + suction if motive is not None and suction is not None else None
        key = _EJECTOR_EXP_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "c1_return_pump_tespy":
        key = _C1_TESPY_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "ejector_boost":
        key = _BOOST_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "open_base":
        key = _OPEN_BASE_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid in ("open_ejector_evap", "open_ejector_evap_cond", "open_ejector_evap_two_stage"):
        key = _OPEN_EJ_EVAP_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "open_ejector_expansion":
        key = _OPEN_EJ_EXP_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "n_stage_intercooler":
        return _flow(result, "m1") or _clean(result.mass_flow_kg_per_s)
    if tid == "n_stage_flash_cascade":
        n = max((int(k[1:]) for k in result.mass_flows_kg_per_s if k.startswith("m")), default=0)
        if role in ("evap_outlet", "evap_inlet"):
            return _flow(result, "m1")
        if role == "cond_outlet":
            return _flow(result, f"m{n}")  # condenser flow m_N (single stream to valve)
        if (m := _TANK_INLET_RE.match(role)) is not None:
            return _flow(result, f"m{int(m.group(1)) + 1}")
        if (m := _TANK_LIQUID_RE.match(role)) is not None:
            return _flow(result, f"m{m.group(1)}")
        if (m := _TANK_VAPOR_RE.match(role)) is not None:
            return _flow(result, f"m{int(m.group(1)) + 1}")
        if (m := _COMP_RE.match(role)) is not None:
            return _flow(result, f"m{m.group(1)}")
    return None


def _flows(result: Result, conditions: Conditions) -> FlowsOut:
    """Flux énergétiques : totaux et par étage, dérivés des champs existants."""
    extras: dict[str, float] = {}
    if result.status != "ok":
        return FlowsOut(Q_evap_W=_clean(conditions.Q_evap_W))
    q_gen_raw = result.thermal_input_power_W
    q_gen = _clean(q_gen_raw) if q_gen_raw not in (None, 0.0) else None
    if result.topology_id == "steam_jet_single":
        w_comp, w_pump = None, _clean(result.electric_power_W)
    elif result.topology_id == "ejector_boost":
        w_comp = _clean(result.diagnostics.get("compressor_power_W"))
        w_pump = _clean(result.diagnostics.get("pump_power_W"))
    elif result.topology_id == "c1_return_pump_tespy":
        w_comp = _clean(result.diagnostics.get("compressor_power_W"))
        w_pump = _clean(result.diagnostics.get("pump_power_W"))
        by_role = {sp.role: sp for sp in result.state_points}
        m_mp, m_rp = _flow(result, "motive"), _flow(result, "return_liquid")
        h_m_in, h_m_out = by_role.get("motive_pump_in"), by_role.get("ejector_motive_in")
        h_r_in, h_r_out = by_role.get("sep_liquid_out"), by_role.get("return_pump_out")
        if m_mp is not None and h_m_in is not None and h_m_out is not None:
            extras["W_pump_1_W"] = m_mp * (h_m_out.h_J_per_kg - h_m_in.h_J_per_kg)
        if m_rp is not None and h_r_in is not None and h_r_out is not None:
            extras["W_pump_2_W"] = m_rp * (h_r_out.h_J_per_kg - h_r_in.h_J_per_kg)
    elif result.topology_id == "ejector_expansion":
        # Réseau TESPy V1 : pompe primaire motrice comptée séparément.
        w_comp = _clean(result.diagnostics.get("compressor_power_W"))
        w_pump = _clean(result.diagnostics.get("motive_pump_power_W"))
    elif result.topology_id in (
        "open_base", "open_ejector_evap", "open_ejector_evap_cond",
        "open_ejector_evap_two_stage", "open_ejector_expansion",
    ):
        w_comp = _clean(result.diagnostics.get("compressor_power_W"))
        w_pump = _clean(result.diagnostics.get("pump_power_W"))
        if (w_p1 := _clean(result.diagnostics.get("cold_pump_power_W"))) is not None:
            extras["W_pump_1_W"] = w_p1
        if (w_p2 := _clean(result.diagnostics.get("hot_pump_power_W"))) is not None:
            extras["W_pump_2_W"] = w_p2
    else:
        w_comp, w_pump = _clean(result.electric_power_W), None
    # Puissances compresseur par étage depuis points d'état et débits d'étage.
    specs, _reason = stage_specs_for(result)
    if specs:
        by_role = {sp.role: sp for sp in result.state_points}
        for i, spec in enumerate(specs, start=1):
            inlet, discharge = by_role.get(spec.inlet_role), by_role.get(spec.discharge_role)
            flow = (result.mass_flow_kg_per_s if spec.flow_key is None
                    else result.mass_flows_kg_per_s.get(spec.flow_key))
            if inlet is not None and discharge is not None and flow is not None:
                extras[f"W_comp_{i}_W"] = float(flow) * (discharge.h_J_per_kg - inlet.h_J_per_kg)
    duties = list(result.stage_intercooler_duties_W)
    for i, duty in enumerate(duties, start=1):
        extras[f"Q_int_{i}_W"] = float(duty)
    return FlowsOut(
        Q_evap_W=_clean(conditions.Q_evap_W),
        Q_cond_W=_clean(result.condenser_duty_W),
        Q_gen_W=q_gen,
        W_comp_W=w_comp,
        W_pump_W=w_pump,
        Q_int_W=_clean(result.intercooler_duty_W),
        **extras,
    )


def result_to_json(result: Result, conditions: Conditions) -> ResultOut:
    """Sérialise un Result de cycle en objet du contrat v1.0.

Rôle :
    À utiliser pour transformer le Result physique en objet JSON du
    contrat v1.0 renvoyé au client. La fonction copie les champs
    existants et dérive les flux par étage des débits nommés, sans
    jamais recalculer la physique du cycle.
Entrées (unités) :
    ``result`` (Result physique) ; ``conditions`` (Conditions : T_evap_K,
    T_cond_K en K ; Q_evap_W en W ; T_source_K en K ou None).

Sorties (unités) :
    ``ResultOut`` : statut, COP (alias COP, 1), puissances et duties (W),
    débits nommés (kg/s), points d'état (SI, débit massique par état
    ou null aux branchements), listes par étage, diagnostics (SI),
    paramètres utilisés et ``flows`` (W, totaux et par étage).

Équations :
    Copie des champs existants ; flux par étage = débit d'étage fois
    (h_refoulement − h_aspiration) de ses deux états ; Q_int_k.. depuis
    les duties d'échangeur existants. Aucun recalcul physique.

Hypothèses :
    Les valeurs non finies deviennent null ; en statut non-ok, les champs
    numériques sont null et les points d'état sont ceux du Result (vides).

Limites :
    Le débit massique d'un état est null aux rôles de branchement
    (cond_outlet du jet de vapeur et du boost) ; les champs par étage
    absents restent des listes vides (voir les lacunes connues du contrat).

Statuts :
    Aucune exception propre : toute entrée physique donne un objet sérialisé.

Références :
    TODO: à compléter après vérification des sources.
"""
    return ResultOut(
        topology_id=result.topology_id,
        status=result.status,
        reason=result.reason,
        warnings=list(result.warnings),
        cop_basis=result.cop_basis,
        COP=_clean(result.cop),
        electric_power_W=_clean(result.electric_power_W),
        thermal_input_W=_clean(result.thermal_input_power_W),
        mass_flows_kg_per_s={
            k: float(v) for k, v in result.mass_flows_kg_per_s.items() if math.isfinite(float(v))
        },
        state_points=[
            StatePointOut(
                index=sp.id, role=sp.role, label=sp.label,
                T_K=_clean(sp.T_K), P_Pa=_clean(sp.P_Pa), h_J_per_kg=_clean(sp.h_J_per_kg),
                s_J_per_kgK=_clean(sp.s_J_per_kgK), rho_kg_per_m3=_clean(sp.rho_kg_per_m3),
                x=_clean(sp.x), mass_flow_kg_per_s=_state_mass_flow(result, sp),
            )
            for sp in result.state_points
        ],
        stage_pressure_ratios=[float(v) for v in result.stage_pressure_ratios],
        stage_discharge_temperatures_K=[float(v) for v in result.stage_discharge_temperatures_K],
        stage_suction_volume_flows_m3_per_s=[float(v) for v in result.stage_suction_volume_flows_m3_per_s],
        stage_intercooler_duties_W=[float(v) for v in result.stage_intercooler_duties_W],
        intercooler_duty_W=_clean(result.intercooler_duty_W),
        suction_volume_flow_m3_per_s=_clean(result.suction_volume_flow_m3_per_s),
        pressure_ratio=_clean(result.pressure_ratio),
        discharge_temperature_K=_clean(result.discharge_temperature_K),
        diagnostics={k: _clean(v) for k, v in result.diagnostics.items()},
        parameters=dict(result.parameters_used),
        flows=_flows(result, conditions),
    )


def criteria_to_json(criteria: CriteriaResult) -> CriteriaResultOut:
    """Sérialise un CriteriaResult en objet du contrat v1.0.

Rôle :
    À utiliser pour sérialiser les critères calculés en conservant,
    pour chaque valeur absente, la raison de son absence. Les
    nombres non finis deviennent null afin que le JSON reste valide
    et que le client ne lise jamais un nombre inventé.
Entrées (unités) :
    ``criteria`` (CriteriaResult : valeurs en SI ou None, raisons,
    avertissements, cop_basis).

Sorties (unités) :
    ``CriteriaResultOut`` : valeurs nettoyées (NaN/Infini -> null),
    raisons filtrées sur les clés nulles, avertissements, cop_basis.

Équations :
    Aucune : conversion des non-finis en null seulement.

Hypothèses :
    Chaque valeur null conserve sa raison.

Limites :
    Ne recalcule aucun critère.

Statuts :
    Aucune exception propre.

Références :
    TODO: à compléter après vérification des sources.
"""
    values = {k: _clean(v) for k, v in criteria.values.items()}
    return CriteriaResultOut(
        values=values,
        reasons={k: r for k, r in criteria.reasons.items() if values.get(k) is None},
        warnings=list(criteria.warnings),
        cop_basis=criteria.cop_basis,
    )


def _edge_mass_flow(result: Result | None, mass_flow_key: str | None) -> float | None:
    """Résout le débit d'une arête depuis sa clé de référence (dont « total »)."""
    if mass_flow_key is None or result is None:
        return None
    if mass_flow_key == "total":
        motive, suction = _flow(result, "motive"), _flow(result, "suction")
        return motive + suction if motive is not None and suction is not None else None
    return _flow(result, mass_flow_key)


def graph_to_json(graph: Graph, result: Result | None = None) -> GraphOut:
    """Sérialise un graphe central en résolvant les débits de ses arêtes.

Rôle :
    À utiliser pour préparer un graphe à l'affichage en résolvant le
    débit massique de chaque arête réfrigérante. Sans Result associé
    (graphe demandé seul), tous les débits restent null plutôt que
    d'être estimés.
Entrées (unités) :
    ``graph`` (Graph de graphs.py : nœuds, arêtes avec state_role,
    flow_key et mass_flow_key) ; ``result`` (Result associé, ou None
    pour un graphe demandé sans simulation).

Sorties (unités) :
    ``GraphOut`` : nœuds (id, type, libellé, stage, editable_params,
    position) et arêtes (kind, state_role, flow_key,
    mass_flow_kg_per_s résolu ou null, label).

Équations :
    Débit d'arête = mass_flows[mass_flow_key] (ou motive+suction pour la
    clé « total »), null pour les arêtes chaleur/travail.

Hypothèses :
    Sans résultat, tous les débits d'arêtes sont null.

Limites :
    Ne recalcule ni ne modifie la structure du graphe.

Statuts :
    Aucune exception propre : les clés inconnues donnent null.

Références :
    TODO: à compléter après vérification des sources.
"""
    return GraphOut(
        topology_id=graph.topology_id,
        params_echo=dict(graph.params_echo),
        nodes=[
            NodeOut(
                id=n.id, type=n.type, label=n.label, stage=n.stage,
                editable_params=list(n.editable_params),
                position=PositionOut(x=n.position[0], y=n.position[1]),
            )
            for n in graph.nodes
        ],
        edges=[
            EdgeOut(
                id=e.id, source=e.source, target=e.target, kind=e.kind,  # type: ignore[arg-type]
                state_role=e.state_role, flow_key=e.flow_key,
                mass_flow_kg_per_s=_edge_mass_flow(result, e.mass_flow_key),
                label=e.label,
            )
            for e in graph.edges
        ],
    )


def topology_to_json(topology_id: str):
    """Sérialise la TopologySpec d'une topologie.

Rôle :
    À utiliser pour renvoyer la description d'une topologie au
    client, par exemple pour construire les formulaires de
    paramètres. La fonction délègue au builder de spécifications et
    ne lance aucune simulation.
Entrées (unités) :
    ``topology_id`` (str, clé du registre).

Sorties (unités) :
    ``TopologySpecOut`` (voir api/topology.py).

Équations :
    Aucune : conversion directe du builder de spécifications.

Hypothèses :
    Aucune physique n'est évaluée.

Limites :
    Lève ValueError si la topologie est inconnue (via le builder).

Statuts :
    ``ValueError`` pour un identifiant inconnu (erreur de programmation).

Références :
    TODO: à compléter après vérification des sources.
"""
    return build_topology_spec(topology_id)
