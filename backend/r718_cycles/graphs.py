"""Graphes de circuits par topologie (fonctions pures, sans pydantic).

Le canvas du frontend rend ces graphes tels quels : aucun schéma de circuit
n'est codé en dur côté client (voir ``docs/decisions/006-dessins-serveur.md``). Chaque constructeur reçoit les
paramètres du cycle et produit les nœuds et arêtes du contrat v1.0 ; les
cascades sont construites par boucles sur N (aucune logique N=2 codée en dur).

Types de nœuds : ``evaporator``, ``condenser``, ``compressor``, ``flash_tank``,
``intercooler``, ``expansion_valve``, ``ejector``, ``generator``, ``pump``,
``separator``, ``mixer`` (réservé, utilisé par aucune topologie),
``heat_sink``, ``heat_source``, ``power_source``, ``load``.
Arêtes : ``refrigerant`` (avec ``state_role`` et une clé de débit massique
résolue par la sérialisation), ``heat`` et ``work`` (avec ``flow_key`` vers
les flux du résultat). Un nœud ``load`` alimente l'évaporateur (chaleur) et un
nœud ``power_source`` alimente chaque compresseur et pompe (travail).

Rôles internes (dans les points d'état, sur aucune arête) : ``nozzle_exit``
et ``mixing_section`` des trois cycles éjecteur (``INTERNAL_ROLES``).

Comptages (nœuds/arêtes) : simple_stage 7/7 ; two_stage_flash_tank 10/12 ;
two_stage_intercooler 9/11 ; n_stage_flash_cascade (3N+4)/(5N+2) ;
n_stage_intercooler (2N+5)/(4N+3) ; steam_jet_single 10/11 ;
ejector_expansion 9/10 ; ejector_boost 11/13. À N=1, les deux cascades
donnent la même structure que simple_stage (7/7).

Invariants (testés) : identifiants uniques ; extrémités d'arêtes existantes ;
tout rôle d'arête existe dans les points d'état du même cycle évalué aux
mêmes paramètres ; tout rôle d'état apparaît sur une arête ou est interne ;
la masse est conservée à chaque nœud mécaniquement connecté au réfrigérant
(entrées = sorties, y compris éjecteur, ballons flash et séparateur).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

NodeType = str  # evaporator|condenser|compressor|flash_tank|intercooler|expansion_valve|ejector|generator|pump|separator|mixer|heat_sink|heat_source|power_source|load

@dataclass(frozen=True)
class GraphNode:
    """Nœud d'un graphe de circuit.

    Rôle :
        À utiliser dans les builders de graphs.py pour décrire un composant du circuit (évaporateur, compresseur, éjecteur, ballon flash, pompe, etc.) vu par le canvas. La position n'est qu'un indice de disposition : le frontend peut réorganiser librement les nœuds.

    Entrées (unités) :
        ``id`` (str unique) ; ``type`` (voir le module) ; ``label`` (str) ; ``stage`` (entier ou None) ; ``editable_params`` (noms) ; ``position`` (x, y entiers, grille logique).

    Sorties (unités) :
        Même objet immuable (dataclass frozen).

    Équations :
        Aucune : donnée de présentation construite par les builders.

    Hypothèses :
        ``position`` n'est qu'un indice pour le frontend, qui peut re-disposer.

    Limites :
        Les noms de paramètres éditables doivent exister dans la spec de la topologie.

    Statuts :
        Aucun statut propre : la construction est totale pour des paramètres valides.

    Références :
        TODO: à compléter après vérification des sources.
    """
    id: str
    type: NodeType
    label: str
    stage: int | None = None
    editable_params: tuple[str, ...] = ()
    position: tuple[int, int] = (0, 0)

@dataclass(frozen=True)
class GraphEdge:
    """Arête d'un graphe de circuit.

    Rôle :
        À utiliser pour relier deux nœuds du circuit : arête réfrigérante portant le rôle d'état et la clé de débit, ou arête de chaleur/travail portant la clé de flux du résultat. La référence est résolue plus tard par la sérialisation, jamais ici.

    Entrées (unités) :
        ``id``/``source``/``target``/``kind``/``label`` ; ``state_role`` (str ou None, arêtes réfrigérantes) ; ``flow_key`` (str ou None, arêtes chaleur/travail, clé dans les flux du résultat) ; ``mass_flow_key`` (str ou None, clé de débit pour la sérialisation).

    Sorties (unités) :
        Même objet immuable (dataclass frozen).

    Équations :
        Aucune : la référence est résolue par la couche de sérialisation.

    Hypothèses :
        Seules les arêtes réfrigérantes portent un débit massique.

    Limites :
        Un rôle inconnu des points d'état serait détecté par les tests de contrat.

    Statuts :
        Aucun statut propre.

    Références :
        TODO: à compléter après vérification des sources.
    """
    id: str
    source: str
    target: str
    kind: str  # refrigerant|heat|work (réfrigérant|chaleur|travail)
    label: str
    state_role: str | None = None
    flow_key: str | None = None  # clé dans Result.flows (arêtes chaleur/travail)
    mass_flow_key: str | None = None  # clé dans Result.mass_flows (arêtes réfrigérantes)

@dataclass(frozen=True)
class Graph:
    """Graphe complet d'une topologie pour des paramètres donnés.

    Rôle :
        À utiliser comme résultat complet d'un builder de graphe : identifiant de topologie, paramètres étalés tels quels, et les nœuds et arêtes du circuit. Il ne contient ni physique ni débits résolus, seulement la structure servie au frontend.

    Entrées (unités) :
        ``topology_id`` (str) ; ``params_echo`` (mapping) ; ``nodes`` et ``edges`` (tuples de GraphNode/GraphEdge).

    Sorties (unités) :
        Même objet immuable (dataclass frozen).

    Équations :
        Aucune : assemblage des nœuds et arêtes par les builders.

    Hypothèses :
        ``params_echo`` est recopié, jamais interprété au-delà de n_stages.

    Limites :
        Les invariants sont testés par topologie dans les tests de contrat.

    Statuts :
        ``ValueError`` depuis ``graph_for`` si la topologie est inconnue ou si n_stages est absent/non entier/< 1 (cascades).

    Références :
        TODO: à compléter après vérification des sources.
    """
    topology_id: str
    params_echo: dict[str, float]
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]

INTERNAL_ROLES: dict[str, frozenset[str]] = {
    "steam_jet_single": frozenset({"nozzle_exit", "mixing_section"}),
    "ejector_expansion": frozenset({"nozzle_exit", "mixing_section"}),
    "ejector_boost": frozenset({"nozzle_exit", "mixing_section"}),
    "open_base": frozenset({"cold_pump_outlet", "hot_pump_outlet"}),
    "open_ejector_evap": frozenset({"nozzle_exit", "mixing_section", "hot_pump_outlet"}),
}

_COMPRESSOR_PARAMS = ("compressor_model", "eta_is")
_EJECTOR_PARAMS = ("ejector_model", "eta_nozzle", "eta_mix", "eta_diffuser")

class _Builder:
    """Assemble nœuds et arêtes dans l'ordre de création."""
    def __init__(self, topology_id: str, params: Mapping[str, float]) -> None:
        self.topology_id = topology_id
        self.params = dict(params)
        self.nodes: list[GraphNode] = []
        self.edges: list[GraphEdge] = []

    def node(self, node_id: str, node_type: str, label: str, x: int, y: int,
             stage: int | None = None, editable: tuple[str, ...] = ()) -> str:
        """Ajoute un nœud au graphe en cours de construction."""
        self.nodes.append(GraphNode(node_id, node_type, label, stage, editable, (x, y)))
        return node_id

    def edge(self, source: str, target: str, kind: str, label: str,
             state_role: str | None = None, flow_key: str | None = None,
             mass_flow_key: str | None = None) -> None:
        """Ajoute une arête entre deux nœuds déjà construits."""
        self.edges.append(GraphEdge(f"edge_{len(self.edges) + 1}", source, target, kind,
                                    label, state_role, flow_key, mass_flow_key))

    def refr(self, source: str, target: str, role: str, mass_key: str) -> None:
        """Ajoute une arête réfrigérante (rôle d'état + clé de débit massique)."""
        self.edge(source, target, "refrigerant", role, state_role=role, mass_flow_key=mass_key)

    def utilities(self, evap: str, cond: str, sink_x: int) -> None:
        """Ajoute les nœuds utilitaires charge et puits de chaleur."""
        self.node("load", "load", "Cooling load", 0, 1)
        self.node("heat_sink", "heat_sink", "Heat sink", sink_x, 1)
        self.edge("load", evap, "heat", "cooling load", flow_key="Q_evap_W")
        self.edge(cond, "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")

    def power(self, targets: list[tuple[str, str]], x: int = 2) -> None:
        """Ajoute la source électrique et ses arêtes de travail."""
        self.node("power_source", "power_source", "Electric supply", x, 3)
        for node_id, flow_key in targets:
            self.edge("power_source", node_id, "work", "electric work", flow_key=flow_key)

    def build(self) -> Graph:
        """Fige les nœuds et arêtes accumulés en un Graph immuable."""
        return Graph(self.topology_id, dict(self.params), tuple(self.nodes), tuple(self.edges))

def _n_stages(params: Mapping[str, float]) -> int:
    """Lit et valide n_stages (entier >= 1) depuis les paramètres."""
    raw = params.get("n_stages")
    if raw is None or isinstance(raw, bool) or float(raw) != int(float(raw)) or int(float(raw)) < 1:
        raise ValueError(f"graph builder requires integer n_stages >= 1, got {raw!r}")
    return int(float(raw))

def _simple_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du cycle simple : évaporateur, compresseur, condenseur, détendeur."""
    b = _Builder("simple_stage", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser", 3, 1); b.node("expansion_valve", "expansion_valve", "Expansion valve", 3, 2)
    b.utilities("evaporator", "condenser", sink_x=4)
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator"); b.refr("compressor_1", "condenser", "comp1_discharge", "evaporator")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator")
    b.power([("compressor_1", "W_comp_1_W")])
    return b.build()

def _two_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du deux-étages à ballon flash (deux détendeurs)."""
    b = _Builder("two_stage_flash_tank", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("flash_tank_1", "flash_tank", "Flash tank 1", 3, 1, stage=1, editable=("P_int_Pa",)); b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=_COMPRESSOR_PARAMS)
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
    """Graphe du deux-étages à échangeur fermé."""
    b = _Builder("two_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1); b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("intercooler_1", "intercooler", "Intercooler 1", 3, 1, stage=1,
           editable=("T_int_out_K", "T_sink_K"))
    b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=_COMPRESSOR_PARAMS); b.node("condenser", "condenser", "Condenser", 5, 1)
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 5, 2)
    b.utilities("evaporator", "condenser", sink_x=6)
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator"); b.refr("compressor_1", "intercooler_1", "comp1_discharge", "evaporator")
    b.refr("intercooler_1", "compressor_2", "intercooler1_outlet", "evaporator"); b.refr("compressor_2", "condenser", "comp2_discharge", "evaporator")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator")
    b.edge("intercooler_1", "heat_sink", "heat", "intercooler heat", flow_key="Q_int_1_W")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W")], x=3)
    return b.build()

def _n_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    """Graphe de la cascade flash pour N étages (boucle sur k)."""
    n = _n_stages(params)
    b = _Builder("n_stage_flash_cascade", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", k + 1, 1,
               stage=k, editable=_COMPRESSOR_PARAMS)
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
    """Graphe de la cascade intercooler pour N étages (boucle sur k)."""
    n = _n_stages(params)
    b = _Builder("n_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", 2 * k, 1,
               stage=k, editable=_COMPRESSOR_PARAMS)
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
    """Graphe du jet de vapeur : générateur, éjecteur, pompe, détendeur."""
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
    """Graphe de l'expansion éjecteur : éjecteur, séparateur, compresseur."""
    b = _Builder("ejector_expansion", params)
    b.node("load", "load", "Cooling load", 0, 1); b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    b.node("ejector", "ejector", "Ejector (expansion device)", 2, 1, editable=_EJECTOR_PARAMS); b.node("separator", "separator", "Separator", 3, 1)
    b.node("compressor_1", "compressor", "Compressor", 4, 1, stage=1, editable=_COMPRESSOR_PARAMS); b.node("condenser", "condenser", "Condenser", 5, 1)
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
    """Graphe du boost hybride : générateur, éjecteur, compresseur, pompe."""
    b = _Builder("ejector_boost", params)
    b.node("load", "load", "Cooling load", 0, 1); b.node("evaporator", "evaporator", "Evaporator", 1, 1)
    b.node("ejector", "ejector", "Ejector", 2, 1, editable=_EJECTOR_PARAMS); b.node("compressor_1", "compressor", "Compressor", 3, 1, stage=1, editable=_COMPRESSOR_PARAMS)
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

def _open_base_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du cycle ouvert à contact direct (SERENADE fig. 7)."""
    b = _Builder("open_base", params)
    b.node("evaporator", "evaporator", "Evaporator vessel", 1, 1)
    b.node("compressor_1", "compressor", "Compressor 1", 2, 1, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 3, 1)
    b.node("pump_cold", "pump", "Cold loop pump", 0, 2, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("valve_cold", "expansion_valve", "Cold loop valve", 1, 2, editable=("T_cold_return_K",))
    b.node("valve_makeup", "expansion_valve", "Condensate return valve", 2, 2)
    b.node("pump_hot", "pump", "Hot loop pump", 4, 2, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 3, 2, editable=("T_hot_return_K",))
    b.utilities("evaporator", "condenser", sink_x=4)
    b.refr("evaporator", "compressor_1", "evap_outlet", "vapor")
    b.refr("compressor_1", "condenser", "comp1_discharge", "vapor")
    b.refr("evaporator", "pump_cold", "evap_liquid_out", "cold_loop")
    b.refr("pump_cold", "valve_cold", "cold_load_outlet", "cold_loop")
    b.refr("valve_cold", "evaporator", "evap_inlet", "cold_loop")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop")
    b.refr("condenser", "valve_makeup", "cond_outlet", "makeup")
    b.refr("valve_makeup", "evaporator", "makeup_inlet", "makeup")
    b.power(
        [
            ("compressor_1", "W_comp_1_W"),
            ("pump_cold", "W_pump_1_W"),
            ("pump_hot", "W_pump_2_W"),
        ],
        x=2,
    )
    return b.build()


def _open_ejector_evap_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du cycle ouvert avec éjecteur côté évaporateur (SERENADE fig. 10)."""
    b = _Builder("open_ejector_evap", params)
    b.node("sep2", "separator", "Evaporator sep2", 1, 2); b.node("pump_cold", "pump", "Cold loop pump", 0, 2, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("evaporator", "evaporator", "Cold load (evap)", 0, 1, editable=("T_cold_return_K",)); b.node("ejector", "ejector", "Evap ejector", 1, 1, editable=_EJECTOR_PARAMS)
    b.node("sep1", "separator", "Ejector sep1", 2, 1); b.node("valve_sep1", "expansion_valve", "Sep1 valve (eV2)", 2, 2)
    b.node("compressor_1", "compressor", "Compressor 1", 3, 1, stage=1, editable=_COMPRESSOR_PARAMS); b.node("condenser", "condenser", "Condenser vessel", 4, 1)
    b.node("valve_makeup", "expansion_valve", "Condensate valve (eV1)", 3, 2); b.node("pump_hot", "pump", "Hot loop pump", 5, 2, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 4, 2, editable=("T_hot_return_K",))
    b.node("load", "load", "Cooling load", -1, 1); b.node("heat_sink", "heat_sink", "Heat sink", 5, 1)
    b.edge("load", "evaporator", "heat", "cooling load", flow_key="Q_evap_W"); b.edge("condenser", "heat_sink", "heat", "condenser heat", flow_key="Q_cond_W")
    b.refr("sep2", "pump_cold", "evap_liquid_out", "cold_loop"); b.refr("pump_cold", "evaporator", "cold_pump_outlet", "cold_loop")
    b.refr("evaporator", "ejector", "cold_load_outlet", "cold_loop"); b.refr("sep2", "ejector", "evap_outlet", "suction")
    b.refr("ejector", "sep1", "ejector_outlet", "ejector_total"); b.refr("sep1", "compressor_1", "sep1_vapor_out", "vapor")
    b.refr("sep1", "valve_sep1", "sep1_liquid_out", "sep1_liquid"); b.refr("valve_sep1", "sep2", "sep1_return_inlet", "sep1_liquid")
    b.refr("compressor_1", "condenser", "comp1_discharge", "vapor"); b.refr("condenser", "valve_makeup", "cond_outlet", "makeup")
    b.refr("valve_makeup", "sep2", "makeup_inlet", "makeup"); b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop"); b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop")
    b.power([("compressor_1", "W_comp_1_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], x=3)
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
    "open_base": _open_base_graph,
    "open_ejector_evap": _open_ejector_evap_graph,
}

def graph_for(topology_id: str, params: Mapping[str, float]) -> Graph:
    """Construit le graphe d'une topologie aux paramètres donnés.

Rôle :
    À utiliser côté construction de graphe (API ou tests de contrat)
    pour obtenir la structure d'un circuit aux paramètres donnés,
    sans lancer aucun cycle. Le résultat ne contient ni débits ni
    physique : la sérialisation les résoudra ensuite depuis le
    Result associé.
Entrées (unités) :
    ``topology_id`` (str enregistrée) ; ``params`` (mapping, unités du
    contrat ; n_stages entier >= 1 pour les cascades).

Sorties (unités) :
    ``Graph`` : topology_id, params_echo, nœuds et arêtes du contrat v1.0
    (nœuds, arêtes, débits résolus plus tard par la sérialisation).

Équations :
    Formules de comptage par topologie dans la docstring du module ;
    les arêtes suivent la boucle et les rôles de chaque cycle.

Hypothèses :
    Aucune physique n'est recalculée : seules la structure et les références
    (state_role, flow_key, mass_flow_key) sont construites.

Limites :
    Sans résultat associé, les débits massiques des arêtes restent à résoudre
    (null côté API) ; les positions sont des indices grossiers.

Statuts :
    ``ValueError`` si la topologie est inconnue ou si n_stages est invalide
    (erreur de programmation côté API).

Références :
    TODO: à compléter après vérification des sources.
"""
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
