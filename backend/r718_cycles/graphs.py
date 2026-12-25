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

Ports : chaque arête nomme ses ports sémantiques (``source_port``/``target_port``,
registre ``NODE_PORTS`` : motive/suction, liquid/vapour, chaud/froid…) ; validateurs
dans ``_Builder`` — réutilisation admise uniquement aux ports té déclarés
(``TEE_PORTS`` : vaisseaux ouverts, condensats partagés, ballons flash).

Comptages (nœuds/arêtes) : simple_stage 7/7 ; two_stage_flash_tank 10/12 ;
two_stage_intercooler 9/11 ; n_stage_flash_cascade (3N+4)/(5N+2) ;
n_stage_intercooler (2N+5)/(4N+3) ; steam_jet_single 10/11 ;
ejector_expansion 9/10 ; ejector_boost 11/13. À N=1, les deux cascades
donnent la même structure que simple_stage (7/7).

Disposition (positions entières x vers la droite, y vers le bas) : les
builders sont l'unique source de mise en page — le frontend rend les
positions telles quelles, sans réorganisation. Convention de lecture
pour tous les circuits fermés : condenseur en haut, évaporateur en bas,
compression à droite avec écoulement vers le haut, détente à gauche avec
écoulement vers le bas ; les cycles multi-étages empilent une bande
horizontale par étage (pression croissante vers le haut, étage 1 en bas),
chaque ``stage`` formant un cadre côté frontend ; éjecteur et sa boucle
motrice sont groupés à côté de la boucle principale. Les cycles ouverts
referment visuellement leurs boucles d'eau autour des vaisseaux, ports
externes séparés, sans arête ajoutée. Aucune boîte de nœud ne chevauche
une autre (cellules distinctes, invariant testé).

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
        ``position`` est la disposition autoritaire servie au frontend,
        qui la rend telle quelle (convention de la docstring du module).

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
        ``id``/``source``/``target``/``kind``/``label`` ; ``source_port``/``target_port`` (ports sémantiques nommés des nœuds extrémités, voir ``NODE_PORTS``) ; ``state_role`` (str ou None, arêtes réfrigérantes) ; ``flow_key`` (str ou None, arêtes chaleur/travail, clé dans les flux du résultat) ; ``mass_flow_key`` (str ou None, clé de débit pour la sérialisation).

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
    source_port: str  # port sémantique du nœud source (voir NODE_PORTS)
    target_port: str  # port sémantique du nœud cible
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
    "open_ejector_evap_cond": frozenset({"nozzle_exit", "mixing_section", "hot_pump_outlet", "cond_pump_outlet"}),
    "open_ejector_evap_two_stage": frozenset({"nozzle_exit", "mixing_section", "hot_pump_outlet"}),
    "open_ejector_expansion": frozenset({"nozzle_exit", "mixing_section", "cold_pump_outlet", "hot_pump_outlet"}),
}

_COMPRESSOR_PARAMS = ("compressor_model", "eta_is")
_EJECTOR_PARAMS = ("ejector_model", "eta_nozzle", "eta_mix", "eta_diffuser")

# Ports sémantiques par type de nœud : port -> (genre d'arête, sens).
# Le renderer frontend place chaque extrémité d'arête sur le port nommé ;
# aucun rattachement n'est déduit de l'ordre des arêtes.
_RI, _RO = ("refrigerant", "in"), ("refrigerant", "out")
_HI, _HO = ("heat", "in"), ("heat", "out")
_CP: dict[str, tuple[str, str]] = {"suction": _RI, "discharge": _RO, "power": ("work", "in")}
_HX_R: dict[str, tuple[str, str]] = {"refrigerant_in": _RI, "refrigerant_out": _RO}
_HX_HOT: dict[str, tuple[str, str]] = {**_HX_R, "hot_in": _HI, "cold_out": _HO}
_HX_COLD: dict[str, tuple[str, str]] = {**_HX_R, "cold_in": _HI, "hot_out": _HO}
_SEP: dict[str, tuple[str, str]] = {"inlet": _RI, "inlet_2": _RI, "vapour_out": _RO, "liquid_out": _RO}
NODE_PORTS: dict[str, dict[str, tuple[str, str]]] = {
    "compressor": _CP, "pump": _CP, "expansion_valve": {"in": _RI, "out": _RO},
    "evaporator": _HX_HOT, "generator": _HX_HOT, "condenser": _HX_COLD, "intercooler": _HX_COLD,
    "ejector": {"motive": _RI, "suction": _RI, "outlet": _RO}, "separator": _SEP, "flash_tank": _SEP,
    "mixer": {"in_1": _RI, "in_2": _RI, "out": _RO}, "splitter": {"in": _RI, "out_1": _RO, "out_2": _RO},
    "load": {"out": _HO}, "heat_sink": {"in": _HI}, "heat_source": {"out": _HO},
    "power_source": {"out": ("work", "out")},
}

# Té valables dans toutes les topologies : la source électrique alimente
# plusieurs machines, le puits de chaleur reçoit plusieurs échangeurs.
GLOBAL_TEE_PORTS: frozenset[tuple[str, str]] = frozenset({
    ("type:power_source", "out"), ("type:heat_sink", "in"),
})

# Ports multi-flux (té) : un port nommé peut porter plusieurs arêtes dans
# ces topologies (vaisseaux ouverts à contact direct, condensats partagés).
_TEE_OPEN = frozenset({("ejector", "suction"), ("condenser", "refrigerant_in"), ("condenser", "refrigerant_out")})
_TEE_BOTH = frozenset({("evaporator", "refrigerant_in"), ("evaporator", "refrigerant_out"), ("condenser", "refrigerant_in"), ("condenser", "refrigerant_out")})
TEE_PORTS: dict[str, frozenset[tuple[str, str]]] = {
    "two_stage_flash_tank": frozenset({("type:flash_tank", "inlet")}),
    "n_stage_flash_cascade": frozenset({("type:flash_tank", "inlet")}),
    "steam_jet_single": frozenset({("condenser", "refrigerant_out")}),
    "ejector_boost": frozenset({("condenser", "refrigerant_out")}),
    "open_base": _TEE_BOTH, "open_ejector_expansion": _TEE_BOTH,
    "open_ejector_evap": _TEE_OPEN, "open_ejector_evap_two_stage": _TEE_OPEN,
    "open_ejector_evap_cond": frozenset({("ejector_evap", "suction"), ("condenser", "refrigerant_in"), ("condenser", "refrigerant_out")}),
}

class _Builder:
    """Assemble nœuds et arêtes dans l'ordre de création.

    Chaque arête nomme explicitement ses ports sémantiques ; ils sont
    validés contre ``NODE_PORTS`` dès la construction (type de nœud,
    genre et sens), et la réutilisation d'un port n'est admise que pour
    les ports té déclarés (``TEE_PORTS``).
    """
    def __init__(self, topology_id: str, params: Mapping[str, float]) -> None:
        self.topology_id = topology_id
        self.params = dict(params)
        self.nodes: list[GraphNode] = []
        self.edges: list[GraphEdge] = []
        self._types: dict[str, str] = {}

    def node(self, node_id: str, node_type: str, label: str, x: int, y: int,
             stage: int | None = None, editable: tuple[str, ...] = ()) -> str:
        """Ajoute un nœud au graphe en cours de construction."""
        self.nodes.append(GraphNode(node_id, node_type, label, stage, editable, (x, y)))
        self._types[node_id] = node_type
        return node_id

    def _check_port(self, node_id: str, port: str, kind: str, direction: str) -> None:
        """Valide un port nommé contre le registre du type du nœud."""
        node_type = self._types.get(node_id)
        ports = NODE_PORTS.get(node_type or "", {})
        if ports.get(port) != (kind, direction):
            raise ValueError(f"{self.topology_id}: port {node_id}.{port} is {ports.get(port)}, expected {(kind, direction)}")

    def edge(self, source: str, target: str, kind: str, label: str,
             source_port: str, target_port: str,
             state_role: str | None = None, flow_key: str | None = None,
             mass_flow_key: str | None = None) -> None:
        """Ajoute une arête entre deux nœuds déjà construits, ports nommés."""
        self._check_port(source, source_port, kind, "out")
        self._check_port(target, target_port, kind, "in")
        self.edges.append(GraphEdge(f"edge_{len(self.edges) + 1}", source, target, kind, label,
                                    source_port, target_port, state_role, flow_key, mass_flow_key))

    def refr(self, source: str, target: str, role: str, mass_key: str,
             source_port: str, target_port: str) -> None:
        """Ajoute une arête réfrigérante (rôle d'état + clé de débit massique)."""
        self.edge(source, target, "refrigerant", role, source_port, target_port,
                  state_role=role, mass_flow_key=mass_key)

    def utilities(self, evap: str, cond: str, load_xy: tuple[int, int],
                  sink_xy: tuple[int, int]) -> None:
        """Ajoute les nœuds utilitaires charge et puits de chaleur, aux positions données."""
        self.node("load", "load", "Cooling load", load_xy[0], load_xy[1])
        self.node("heat_sink", "heat_sink", "Heat sink", sink_xy[0], sink_xy[1])
        self.edge("load", evap, "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
        self.edge(cond, "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")

    def power(self, targets: list[tuple[str, str]], at: tuple[int, int]) -> None:
        """Ajoute la source électrique en ``at`` et ses arêtes de travail."""
        self.node("power_source", "power_source", "Electric supply", at[0], at[1])
        for node_id, flow_key in targets:
            self.edge("power_source", node_id, "work", "electric work", "out", "power", flow_key=flow_key)

    def build(self) -> Graph:
        """Fige les nœuds et arêtes accumulés en un Graph immuable (ports té validés)."""
        tees = TEE_PORTS.get(self.topology_id, frozenset())
        seen: dict[tuple[str, str], int] = {}
        for edge in self.edges:
            for node_id, port in ((edge.source, edge.source_port), (edge.target, edge.target_port)):
                key = (node_id, port)
                seen[key] = seen.get(key, 0) + 1
                type_key = (f"type:{self._types[node_id]}", port)
                allowed = key in tees or type_key in tees or type_key in GLOBAL_TEE_PORTS
                if seen[key] > 1 and not allowed:
                    raise ValueError(f"{self.topology_id}: port {node_id}.{port} used {seen[key]} times (not a declared tee)")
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
    b.node("evaporator", "evaporator", "Evaporator", 2, 4); b.node("compressor_1", "compressor", "Compressor 1", 4, 2, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser", 3, 0); b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2)
    b.utilities("evaporator", "condenser", load_xy=(0, 4), sink_xy=(4, 0))
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator", "refrigerant_out", "suction"); b.refr("compressor_1", "condenser", "comp1_discharge", "evaporator", "discharge", "refrigerant_in")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator", "refrigerant_out", "in"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W")], at=(5, 2))
    return b.build()

def _two_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du deux-étages à ballon flash (deux détendeurs)."""
    b = _Builder("two_stage_flash_tank", params)
    b.node("evaporator", "evaporator", "Evaporator", 2, 4); b.node("compressor_1", "compressor", "Compressor 1", 4, 3, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("flash_tank_1", "flash_tank", "Flash tank 1", 4, 2, stage=1, editable=("P_int_Pa",)); b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser", 3, 0); b.node("expansion_valve_1", "expansion_valve", "Expansion valve (to tank)", 1, 1)
    b.node("expansion_valve_2", "expansion_valve", "Expansion valve (to evaporator)", 1, 3)
    b.utilities("evaporator", "condenser", load_xy=(0, 4), sink_xy=(4, 0))
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator", "refrigerant_out", "suction"); b.refr("compressor_1", "flash_tank_1", "comp1_discharge", "evaporator", "discharge", "inlet")
    b.refr("condenser", "expansion_valve_1", "cond_outlet", "condenser", "refrigerant_out", "in"); b.refr("expansion_valve_1", "flash_tank_1", "tank1_inlet", "condenser", "out", "inlet")
    b.refr("flash_tank_1", "compressor_2", "tank1_vapor_out", "condenser", "vapour_out", "suction"); b.refr("flash_tank_1", "expansion_valve_2", "tank1_liquid_out", "evaporator", "liquid_out", "in")
    b.refr("expansion_valve_2", "evaporator", "evap_inlet", "evaporator", "out", "refrigerant_in"); b.refr("compressor_2", "condenser", "comp2_discharge", "condenser", "discharge", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W")], at=(5, 2))
    return b.build()

def _two_stage_intercooler_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du deux-étages à échangeur fermé."""
    b = _Builder("two_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 2, 4); b.node("compressor_1", "compressor", "Compressor 1", 4, 3, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("intercooler_1", "intercooler", "Intercooler 1", 4, 2, stage=1,
           editable=("T_int_out_K", "T_sink_K"))
    b.node("compressor_2", "compressor", "Compressor 2", 4, 1, stage=2, editable=_COMPRESSOR_PARAMS); b.node("condenser", "condenser", "Condenser", 3, 0)
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2)
    b.utilities("evaporator", "condenser", load_xy=(0, 4), sink_xy=(4, 0))
    b.refr("evaporator", "compressor_1", "evap_outlet", "evaporator", "refrigerant_out", "suction"); b.refr("compressor_1", "intercooler_1", "comp1_discharge", "evaporator", "discharge", "refrigerant_in")
    b.refr("intercooler_1", "compressor_2", "intercooler1_outlet", "evaporator", "refrigerant_out", "suction"); b.refr("compressor_2", "condenser", "comp2_discharge", "evaporator", "discharge", "refrigerant_in")
    b.refr("condenser", "expansion_valve", "cond_outlet", "evaporator", "refrigerant_out", "in"); b.refr("expansion_valve", "evaporator", "evap_inlet", "evaporator", "out", "refrigerant_in")
    b.edge("intercooler_1", "heat_sink", "heat", "intercooler heat", "hot_out", "in", flow_key="Q_int_1_W")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W")], at=(5, 2))
    return b.build()

def _n_stage_flash_graph(params: Mapping[str, float]) -> Graph:
    """Graphe de la cascade flash pour N étages (boucle sur k)."""
    n = _n_stages(params)
    b = _Builder("n_stage_flash_cascade", params)
    b.node("evaporator", "evaporator", "Evaporator", 2, 2 * n + 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", 4, 2 * (n - k) + 1,
               stage=k, editable=_COMPRESSOR_PARAMS)
    for k in range(1, n):
        b.node(f"flash_tank_{k}", "flash_tank", f"Flash tank {k}", 4, 2 * (n - k),
               stage=k, editable=(f"P_int_{k}_Pa",))
    b.node("condenser", "condenser", "Condenser", 3, 0); b.node("heat_sink", "heat_sink", "Heat sink", 4, 0)
    b.node("load", "load", "Cooling load", 0, 2 * n + 1); b.node("expansion_valve_from_condenser", "expansion_valve", "Expansion valve (from condenser)", 1, 2)
    for k in range(2, n):
        b.node(f"expansion_valve_from_tank{k}", "expansion_valve", f"Expansion valve (tank {k})", 1, 2 * (n - k) + 2)
    if n > 1:
        b.node("expansion_valve_from_tank1", "expansion_valve", "Expansion valve (to evaporator)", 1, 2 * n)
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.power([(f"compressor_{k}", f"W_comp_{k}_W") for k in range(1, n + 1)], at=(5, 2 * n + 1))
    b.refr("evaporator", "compressor_1", "evap_outlet", "m1", "refrigerant_out", "suction"); b.refr("compressor_1", "condenser" if n == 1 else "flash_tank_1", "comp1_discharge", "m1", "discharge", "refrigerant_in" if n == 1 else "inlet")
    b.refr("condenser", "expansion_valve_from_condenser", "cond_outlet", f"m{n}", "refrigerant_out", "in")
    if n == 1:
        b.refr("expansion_valve_from_condenser", "evaporator", "evap_inlet", "m1", "out", "refrigerant_in")
    else:
        b.refr("expansion_valve_from_condenser", f"flash_tank_{n - 1}", f"tank{n - 1}_inlet", f"m{n}", "out", "inlet")
        for k in range(n - 1, 0, -1):
            b.refr(f"flash_tank_{k}", f"compressor_{k + 1}", f"tank{k}_vapor_out", f"m{k + 1}", "vapour_out", "suction")
            valve = f"expansion_valve_from_tank{k}"
            b.refr(f"flash_tank_{k}", valve, f"tank{k}_liquid_out", f"m{k}", "liquid_out", "in")
            if k > 1:
                b.refr(valve, f"flash_tank_{k - 1}", f"tank{k - 1}_inlet", f"m{k}", "out", "inlet")
            else:
                b.refr(valve, "evaporator", "evap_inlet", "m1", "out", "refrigerant_in")
            b.refr(f"compressor_{k + 1}", "condenser" if k + 1 == n else f"flash_tank_{k + 1}",
                   f"comp{k + 1}_discharge", f"m{k + 1}", "discharge", "refrigerant_in" if k + 1 == n else "inlet")
    return b.build()

def _n_stage_intercooler_graph(params: Mapping[str, float]) -> Graph:
    """Graphe de la cascade intercooler pour N étages (boucle sur k)."""
    n = _n_stages(params)
    b = _Builder("n_stage_intercooler", params)
    b.node("evaporator", "evaporator", "Evaporator", 2, 2 * n + 1)
    for k in range(1, n + 1):
        b.node(f"compressor_{k}", "compressor", f"Compressor {k}", 4, 2 * (n - k) + 1,
               stage=k, editable=_COMPRESSOR_PARAMS)
        if k < n:
            b.node(f"intercooler_{k}", "intercooler", f"Intercooler {k}", 4, 2 * (n - k) + 2,
                   stage=k, editable=("T_int_out_K", "T_sink_K"))
    b.node("condenser", "condenser", "Condenser", 3, 0); b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, n + 1)
    b.utilities("evaporator", "condenser", load_xy=(0, 2 * n + 1), sink_xy=(4, 0))
    b.refr("evaporator", "compressor_1", "evap_outlet", "m1", "refrigerant_out", "suction")
    for k in range(1, n + 1):
        if k < n:
            b.refr(f"compressor_{k}", f"intercooler_{k}", f"comp{k}_discharge", f"m{k}", "discharge", "refrigerant_in"); b.refr(f"intercooler_{k}", f"compressor_{k + 1}", f"intercooler{k}_outlet", f"m{k + 1}", "refrigerant_out", "suction")
            b.edge(f"intercooler_{k}", "heat_sink", "heat", "intercooler heat", "hot_out", "in", flow_key=f"Q_int_{k}_W")
        else:
            b.refr(f"compressor_{k}", "condenser", f"comp{k}_discharge", f"m{k}", "discharge", "refrigerant_in"); b.refr("condenser", "expansion_valve", "cond_outlet", f"m{n}", "refrigerant_out", "in")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "m1", "out", "refrigerant_in")
    b.power([(f"compressor_{k}", f"W_comp_{k}_W") for k in range(1, n + 1)], at=(5, 2 * n + 1))
    return b.build()

def _steam_jet_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du jet de vapeur : générateur, éjecteur, pompe, détendeur."""
    b = _Builder("steam_jet_single", params)
    b.node("load", "load", "Cooling load", 0, 4); b.node("evaporator", "evaporator", "Evaporator", 2, 4)
    b.node("ejector", "ejector", "Steam-jet ejector", 4, 2, editable=_EJECTOR_PARAMS); b.node("condenser", "condenser", "Condenser", 3, 0)
    b.node("heat_sink", "heat_sink", "Heat sink", 4, 0); b.node("generator", "generator", "Generator", 5, 1, editable=("T_gen_K", "motive_superheat_K"))
    b.node("pump", "pump", "Pump", 5, 3, editable=("eta_pump",)); b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2)
    b.node("heat_source", "heat_source", "Heat source", 6, 1); b.node("power_source", "power_source", "Electric supply", 6, 4)
    b.refr("generator", "ejector", "generator_outlet", "motive", "refrigerant_out", "motive"); b.refr("evaporator", "ejector", "evap_outlet", "suction", "refrigerant_out", "suction")
    b.refr("ejector", "condenser", "ejector_outlet", "condenser", "outlet", "refrigerant_in"); b.refr("condenser", "pump", "cond_outlet", "motive", "refrigerant_out", "suction")
    b.refr("condenser", "expansion_valve", "cond_outlet", "suction", "refrigerant_out", "in"); b.refr("pump", "generator", "pump_outlet", "motive", "discharge", "refrigerant_in")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction", "out", "refrigerant_in")
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("heat_source", "generator", "heat", "generator heat", "out", "hot_in", flow_key="Q_gen_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.edge("power_source", "pump", "work", "electric work", "out", "power", flow_key="W_pump_W")
    return b.build()

def _ejector_expansion_graph(params: Mapping[str, float]) -> Graph:
    """Graphe de l'expansion éjecteur : éjecteur, séparateur, compresseur."""
    b = _Builder("ejector_expansion", params)
    b.node("load", "load", "Cooling load", 0, 4); b.node("evaporator", "evaporator", "Evaporator", 2, 4)
    b.node("ejector", "ejector", "Ejector (expansion device)", 3, 3, editable=(*_EJECTOR_PARAMS, "eta_elbel")); b.node("separator", "separator", "Separator", 4, 3)
    b.node("compressor_1", "compressor", "Compressor", 4, 1, stage=1, editable=_COMPRESSOR_PARAMS); b.node("condenser", "condenser", "Condenser", 2, 0)
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 4); b.node("heat_sink", "heat_sink", "Heat sink", 3, 0)
    b.node("power_source", "power_source", "Electric supply", 5, 2); b.refr("evaporator", "ejector", "evap_outlet", "suction", "refrigerant_out", "suction")
    b.refr("condenser", "ejector", "cond_outlet", "motive", "refrigerant_out", "motive"); b.refr("ejector", "separator", "ejector_outlet", "total", "outlet", "inlet")
    b.refr("separator", "compressor_1", "sep_vapor_out", "motive", "vapour_out", "suction"); b.refr("separator", "expansion_valve", "sep_liquid_out", "suction", "liquid_out", "in")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction", "out", "refrigerant_in"); b.refr("compressor_1", "condenser", "comp_discharge", "motive", "discharge", "refrigerant_in")
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.edge("power_source", "compressor_1", "work", "electric work", "out", "power", flow_key="W_comp_1_W")
    return b.build()

def _ejector_boost_graph(params: Mapping[str, float]) -> Graph:
    """Graphe du boost hybride : générateur, éjecteur, compresseur, pompe."""
    b = _Builder("ejector_boost", params)
    b.node("load", "load", "Cooling load", 0, 4); b.node("evaporator", "evaporator", "Evaporator", 2, 4)
    b.node("ejector", "ejector", "Ejector", 4, 3, editable=_EJECTOR_PARAMS); b.node("compressor_1", "compressor", "Compressor", 4, 1, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser", 3, 0); b.node("heat_sink", "heat_sink", "Heat sink", 4, 0)
    b.node("generator", "generator", "Generator", 5, 3, editable=("T_gen_K", "motive_superheat_K")); b.node("pump", "pump", "Pump", 5, 4, editable=("eta_pump",))
    b.node("expansion_valve", "expansion_valve", "Expansion valve", 1, 2); b.node("heat_source", "heat_source", "Heat source", 6, 3)
    b.node("power_source", "power_source", "Electric supply", 5, 2); b.refr("evaporator", "ejector", "evap_outlet", "suction", "refrigerant_out", "suction")
    b.refr("generator", "ejector", "gen_outlet", "motive", "refrigerant_out", "motive"); b.refr("ejector", "compressor_1", "ejector_outlet", "compressor", "outlet", "suction")
    b.refr("compressor_1", "condenser", "comp_discharge", "compressor", "discharge", "refrigerant_in"); b.refr("condenser", "pump", "cond_outlet", "motive", "refrigerant_out", "suction")
    b.refr("condenser", "expansion_valve", "cond_outlet", "suction", "refrigerant_out", "in"); b.refr("pump", "generator", "pump_outlet", "motive", "discharge", "refrigerant_in")
    b.refr("expansion_valve", "evaporator", "evap_inlet", "suction", "out", "refrigerant_in")
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("heat_source", "generator", "heat", "generator heat", "out", "hot_in", flow_key="Q_gen_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.edge("power_source", "compressor_1", "work", "electric work", "out", "power", flow_key="W_comp_1_W")
    b.edge("power_source", "pump", "work", "electric work", "out", "power", flow_key="W_pump_W")
    return b.build()

from r718_cycles._graph_c1_tespy import build_c1_return_pump_tespy_graph
from r718_cycles._graphs_open import open_graph_builders


GRAPH_BUILDERS: dict[str, Callable[[Mapping[str, float]], Graph]] = {
    "simple_stage": _simple_graph,
    "two_stage_flash_tank": _two_stage_flash_graph,
    "two_stage_intercooler": _two_stage_intercooler_graph,
    "n_stage_flash_cascade": _n_stage_flash_graph,
    "n_stage_intercooler": _n_stage_intercooler_graph,
    "steam_jet_single": _steam_jet_graph,
    "ejector_expansion": _ejector_expansion_graph,
    "ejector_boost": _ejector_boost_graph,
    "c1_return_pump_tespy": lambda p: build_c1_return_pump_tespy_graph(_Builder, p),
    **open_graph_builders(_Builder),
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
        (null côté API) ; les positions portent la disposition complète
        (voir la convention de la docstring du module).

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
    "NODE_PORTS",
    "TEE_PORTS",
    "Graph",
    "GraphEdge",
    "GraphNode",
    "graph_for",
]
