"""Circuit graph descriptions per topology (pure functions, no pydantic).

The frontend canvas renders these graphs; it never hard-codes circuit
drawings. Builders are loop-based for the N-stage cascades (no N=2-only
logic). Edges carry ``state_role`` (the Result state point at the stream,
after the upstream component) and ``mass_flow_key`` — a reference key the
api serialization layer resolves against ``Result.mass_flows_kg_per_s``
(keys are cycle flow names, plus the derived ``"total"`` = motive+suction
where a cycle defines both). Heat/work edges have ``mass_flow_key=None``.

Internal roles (states inside the ejector or separator, not separate
graph edges): ``nozzle_exit`` and ``mixing_section`` in the three ejector
cycles — see ``INTERNAL_ROLES``. Every other state role appears on at
least one refrigerant edge. Utility nodes ``load`` (cooling load),
``power_source`` (electric supply), ``heat_source`` and ``heat_sink``
carry only heat/work edges; refrigerant mass conservation is therefore
only asserted at refrigerant nodes by the contract tests.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

NodeType = str  # evaporator|condenser|compressor|flash_tank|intercooler|expansion_valve|ejector|generator|pump|separator|mixer|heat_sink|heat_source|power_source|load

@dataclass(frozen=True)
class GraphNode:
    id: str
    type: NodeType
    label: str
    stage: int | None = None
    editable_params: tuple[str, ...] = ()
    position: tuple[int, int] = (0, 0)

@dataclass(frozen=True)
class GraphEdge:
    id: str
    source: str
    target: str
    kind: str  # refrigerant|heat|work
    label: str
    state_role: str | None = None
    flow_key: str | None = None  # key into Result.flows (heat/work edges)
    mass_flow_key: str | None = None  # key into Result.mass_flows (refrigerant edges)

@dataclass(frozen=True)
class Graph:
    topology_id: str
    params_echo: dict[str, float]
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]

INTERNAL_ROLES: dict[str, frozenset[str]] = {
    "steam_jet_single": frozenset({"nozzle_exit", "mixing_section"}),
    "ejector_expansion": frozenset({"nozzle_exit", "mixing_section"}),
    "ejector_boost": frozenset({"nozzle_exit", "mixing_section"}),
}

_EJECTOR_PARAMS = ("eta_nozzle", "eta_mix", "eta_diffuser")

class _Builder:
    def __init__(self, topology_id: str, params: Mapping[str, float]) -> None:
        self.topology_id = topology_id
        self.params = dict(params)
        self.nodes: list[GraphNode] = []
        self.edges: list[GraphEdge] = []

    def node(self, node_id: str, node_type: str, label: str, x: int, y: int,
             stage: int | None = None, editable: tuple[str, ...] = ()) -> str:
        self.nodes.append(GraphNode(node_id, node_type, label, stage, editable, (x, y)))
        return node_id

    def edge(self, source: str, target: str, kind: str, label: str,
             state_role: str | None = None, flow_key: str | None = None,
             mass_flow_key: str | None = None) -> None:
        self.edges.append(GraphEdge(f"edge_{len(self.edges) + 1}", source, target, kind,
                                    label, state_role, flow_key, mass_flow_key))

    def refr(self, source: str, target: str, role: str, mass_key: str) -> None:
        self.edge(source, target, "refrigerant", role, state_role=role, mass_flow_key=mass_key)

    def utilities(self, evap: str, cond: str, sink_x: int) -> None:
        self.node("load", "load", "Cooling load", 0, 1)
        self.node("heat_sink", "heat_sink", "Heat sink", sink_x, 1)
        self.edge("load", evap, "heat", "cooling load", flow_key="Q_evap_W")
        self.edge(cond, "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")

    def power(self, targets: list[tuple[str, str]], x: int = 2) -> None:
        self.node("power_source", "power_source", "Electric supply", x, 3)
        for node_id, flow_key in targets:
            self.edge("power_source", node_id, "work", "electric work", flow_key=flow_key)

    def build(self) -> Graph:
        return Graph(self.topology_id, dict(self.params), tuple(self.nodes), tuple(self.edges))

def _n_stages(params: Mapping[str, float]) -> int:
    raw = params.get("n_stages")
    if raw is None or isinstance(raw, bool) or float(raw) != int(float(raw)) or int(float(raw)) < 1:
        raise ValueError(f"graph builder requires integer n_stages >= 1, got {raw!r}")
    return int(float(raw))

def _simple_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("simple_stage", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=("eta_is",))
    b.node("condenser", "condenser", "Condenser", 3, 1); b.node("expansion_valve", "expansion_valve", "Expansion valve", 3, 2)
    b.utilities("evaporator", "condenser", sink_x=4)
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator"); b.refr("compressor_1", "condenser", "comp1_discharge", "evaporator")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator")
    b.power([("compressor_1", "W_comp_1_W")])
    return b.build()

def _two_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("two_stage_flash_tank", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=("eta_is",))
    b.node("flash_tank_1", "flash_tank", "Flash tank 1", 3, 1, stage=1, editable=("P_int_Pa",)); b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=("eta_is",))
    b.node("condenser", "condenser", "Condenser", 5, 1); b.node("expansion_valve_1", "expansion_valve", "Expansion valve (to tank)", 5, 2)
    b.node("expansion_valve_2", "expansion_valve", "Expansion valve (to evaporator)", 2, 2)
    b.utilities("evaporator", "condenser", sink_x=6)
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator"); b.refr("compressor_1", "flash_tank_1", "comp1_discharge", "evaporator")
    b.refr("condenser", "expansion_valve_1", "cond_outlet", "condenser"); b.refr("expansion_valve_1", "flash_tank_1", "tank1_inlet", "condenser")
    b.refr("flash_tank_1", "compressor_2", "tank1_vapor_out", "condenser"); b.refr("flash_tank_1", "expansion_valve_2", "tank1_liquid_out", "evaporator")
    b.refr("expansion_valve_2", "evaporator", "evap_inlet", "evaporator"); b.refr("compressor_2", "condenser", "comp2_discharge", "condenser")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W")], x=3)
    return b.build()

def _two_stage_intercooler_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("two_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=("eta_is",))
    b.node("intercooler_1", "intercooler", "Intercooler 1", 3, 1, stage=1,
           editable=("T_int_out_K", "T_sink_K"))
    b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=("eta_is",)); b.node("condenser", "condenser", "Condenser", 5, 1)
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 5, 2)
    b.utilities("evaporator", "condenser", sink_x=6)
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator"); b.refr("compressor_1", "intercooler_1", "comp1_discharge", "evaporator")
    b.refr("intercooler_1", "compressor_2", "intercooler1_outlet", "evaporator"); b.refr("compressor_2", "condenser", "comp2_discharge", "evaporator")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator")
    b.edge("intercooler_1", "heat_sink", "heat", "intercooler heat", flow_key="Q_int_1_W")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W")], x=3)
    return b.build()

def _n_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    n = _n_stages(params)
    b = _Builder("n_stage_flash_cascade", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", k + 1, 1,
               stage=k, editable=("eta_is",))
    for k in range(1, n):
        b.node(f"flash_tank_{k}", "flash_tank", f"Flash tank {k}", k + 2, 1,
               stage=k, editable=(f"P_int_{k}_Pa",))
    b.node("condenser", "condenser", "Condenser", n + 2, 1); b.node("heat_sink", "heat_sink", "Heat sink", n + 3, 1)
    b.node("load", "load", "Cooling load", 0, 1); b.node("expansion_valve_from_condenser", "expansion_valve", "Expansion valve (from condenser)", n + 2, 2)
    for k in range(2, n):
        b.node(f"expansion_valve_from_tank{k}", "expansion_valve", f"Expansion valve (tank {k})", k + 1, 2)
    if n > 1:
        b.node("expansion_valve_from_tank1", "expansion_valve", "Expansion valve (to evaporator)", 2, 2)
    b.edge("load", "evaporator", "heat", "cooling load", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")
    b.power([(f"compressor_{k}", f"W_comp_{k}_W") for k in range(1, n + 1)], x=2)
    b.refr("evaporator", "compressor_1", "evap_outlet", "m1"); b.refr("compressor_1", "condenser" if n == 1 else "flash_tank_1", "comp1_discharge", "m1")
    b.refr("condenser", "expansion_valve_from_condenser", "cond_outlet", f"m{n}")
    if n == 1:
        b.refr("expansion_valve_from_condenser", "evaporator", "evap_inlet", "m1")
    else:
        b.refr("expansion_valve_from_condenser", f"flash_tank_{n - 1}", f"tank{n - 1}_inlet", f"m{n}")
        for k in range(n - 1, 0, -1):
            b.refr(f"flash_tank_{k}", f"compressor_{k + 1}", f"tank{k}_vapor_out", f"m{k + 1}")
            valve = f"expansion_valve_from_tank{k}"
            b.refr(f"flash_tank_{k}", valve, f"tank{k}_liquid_out", f"m{k}")
            if k > 1:
                b.refr(valve, f"flash_tank_{k - 1}", f"tank{k - 1}_inlet", f"m{k}")
            else:
                b.refr(valve, "evaporator", "evap_inlet", "m1")
            b.refr(f"compressor_{k + 1}", "condenser" if k + 1 == n else f"flash_tank_{k + 1}",
                   f"comp{k + 1}_discharge", f"m{k + 1}")
    return b.build()

def _n_stage_intercooler_graph(params: Mapping[str, float]) -> Graph:
    n = _n_stages(params)
    b = _Builder("n_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", 2 * k, 1,
               stage=k, editable=("eta_is",))
        if k < n:
            b.node(f"intercooler_{k}", "intercooler", f"Intercooler {k}", 2 * k + 1, 1,
                   stage=k, editable=("T_int_out_K", "T_sink_K"))
    b.node("condenser", "condenser", "Condenser", 2 * n + 1, 1); b.node("expansion_valve", "expansion_valve", "Expansion valve", 2 * n + 1, 2)
    b.utilities("evaporator", "condenser", sink_x=2 * n + 2)
    b.refr("evaporator", "compressor_1", "evap_outlet", "m1")
    for k in range(1, n + 1):
        if k < n:
            b.refr(f"compressor_{k}", f"intercooler_{k}", f"comp{k}_discharge", f"m{k}"); b.refr(f"intercooler_{k}", f"compressor_{k + 1}", f"intercooler{k}_outlet", f"m{k + 1}")
            b.edge(f"intercooler_{k}", "heat_sink", "heat", "intercooler heat", flow_key=f"Q_int_{k}_W")
        else:
            b.refr(f"compressor_{k}", "condenser", f"comp{k}_discharge", f"m{k}"); b.refr("condenser", "expansion_valve", "cond_outlet", f"m{n}")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "m1")
    b.power([(f"compressor_{k}", f"W_comp_{k}_W") for k in range(1, n + 1)], x=2)
    return b.build()

def _steam_jet_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("steam_jet_single", params)
    b.node("load", "load", "Cooling load", 0, 1); b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    b.node("ejector", "ejector", "Steam-jet ejector", 2, 1, editable=_EJECTOR_PARAMS); b.node("condenser", "condenser", "Condenser", 3, 1)
    b.node("heat_sink", "heat_sink", "Heat sink", 4, 1); b.node("generator", "generator", "Generator", 2, 2, editable=("T_gen_K", "motive_superheat_K"))
    b.node("pump", "pump", "Pump", 3, 2, editable=("eta_pump",)); b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2)
    b.node("heat_source", "heat_source", "Heat source", 2, 3); b.node("power_source", "power_source", "Electric supply", 3, 3)
    b.refr("generator", "ejector", "generator_outlet", "motive"); b.refr("evaporator", "ejector", "evap_outlet", "suction")
    b.refr("ejector", "condenser", "ejector_outlet", "condenser"); b.refr("condenser", "pump", "cond_outlet", "motive")
    b.refr("condenser", "expansion_valve", "cond_outlet", "suction"); b.refr("pump", "generator", "pump_outlet", "motive")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction")
    b.edge("load", "evaporator", "heat", "cooling load", flow_key="Q_evap_W")
    b.edge("heat_source", "generator", "heat", "generator heat", flow_key="Q_gen_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")
    b.edge("power_source", "pump", "work", "electric work", flow_key="W_pump_W")
    return b.build()

def _ejector_expansion_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("ejector_expansion", params)
    b.node("load", "load", "Cooling load", 0, 1); b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    b.node("ejector", "ejector", "Ejector (expansion device)", 2, 1, editable=_EJECTOR_PARAMS); b.node("separator", "separator", "Separator", 3, 1)
    b.node("compressor_1", "compressor", "Compressor", 4, 1, stage=1, editable=("eta_is",)); b.node("condenser", "condenser", "Condenser", 5, 1)
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2); b.node("heat_sink", "heat_sink", "Heat sink", 6, 1)
    b.node("power_source", "power_source", "Electric supply", 4, 3); b.refr("evaporator", "ejector", "evap_outlet", "suction")
    b.refr("condenser", "ejector", "cond_outlet", "motive"); b.refr("ejector", "separator", "ejector_outlet", "total")
    b.refr("separator", "compressor_1", "sep_vapor_out", "motive"); b.refr("separator", "expansion_valve", "sep_liquid_out", "suction")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction"); b.refr("compressor_1", "condenser", "comp_discharge", "motive")
    b.edge("load", "evaporator", "heat", "cooling load", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")
    b.edge("power_source", "compressor_1", "work", "electric work", flow_key="W_comp_1_W")
    return b.build()

def _ejector_boost_graph(params: Mapping[str, float]) -> Graph:
    b = _Builder("ejector_boost", params)
    b.node("load", "load", "Cooling load", 0, 1); b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    b.node("ejector", "ejector", "Ejector", 2, 1, editable=_EJECTOR_PARAMS); b.node("compressor_1", "compressor", "Compressor", 3, 1, stage=1, editable=("eta_is",))
    b.node("condenser", "condenser", "Condenser", 4, 1); b.node("heat_sink", "heat_sink", "Heat sink", 5, 1)
    b.node("generator", "generator", "Generator", 2, 2, editable=("T_gen_K", "motive_superheat_K")); b.node("pump", "pump", "Pump", 4, 2, editable=("eta_pump",))
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2); b.node("heat_source", "heat_source", "Heat source", 2, 3)
    b.node("power_source", "power_source", "Electric supply", 3, 3); b.refr("evaporator", "ejector", "evap_outlet", "suction")
    b.refr("generator", "ejector", "gen_outlet", "motive"); b.refr("ejector", "compressor_1", "ejector_outlet", "compressor")
    b.refr("compressor_1", "condenser", "comp_discharge", "compressor"); b.refr("condenser", "pump", "cond_outlet", "motive")
    b.refr("condenser", "expansion_valve", "cond_outlet", "suction"); b.refr("pump", "generator", "pump_outlet", "motive")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction")
    b.edge("load", "evaporator", "heat", "cooling load", flow_key="Q_evap_W")
    b.edge("heat_source", "generator", "heat", "generator heat", flow_key="Q_gen_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")
    b.edge("power_source", "compressor_1", "work", "electric work", flow_key="W_comp_1_W")
    b.edge("power_source", "pump", "work", "electric work", flow_key="W_pump_W")
    return b.build()

GRAPH_BUILDERS: dict[str, Callable[[Mapping[str, float]], Graph]] = {
    "simple_stage": _simple_graph,
    "two_stage_flash_tank": _two_stage_flash_graph,
    "two_stage_intercooler": _two_stage_intercooler_graph,
    "n_stage_flash_cascade": _n_stage_flash_graph,
    "n_stage_intercooler": _n_stage_intercooler_graph,
    "steam_jet_single": _steam_jet_graph,
    "ejector_expansion": _ejector_expansion_graph,
    "ejector_boost": _ejector_boost_graph,
}

def graph_for(topology_id: str, params: Mapping[str, float]) -> Graph:
    """Build the circuit graph for ``topology_id`` at ``params``."""
    try:
        builder = GRAPH_BUILDERS[topology_id]
    except KeyError:
        raise ValueError(f"no graph builder for topology {topology_id!r}") from None
    return builder(params)

__all__ = [
    "GRAPH_BUILDERS",
    "INTERNAL_ROLES",
    "Graph",
    "GraphEdge",
    "GraphNode",
    "graph_for",
]
