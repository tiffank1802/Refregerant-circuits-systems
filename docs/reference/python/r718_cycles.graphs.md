# r718_cycles.graphs

Module : `backend/r718_cycles/graphs.py`

<!-- GENERATED:begin -->
## `class GraphNode`

Nœud d'un graphe de circuit.

À utiliser dans les builders de graphs.py pour décrire un composant du circuit (évaporateur, compresseur, éjecteur, ballon flash, pompe, etc.) vu par le canvas. La position n'est qu'un indice de disposition : le frontend peut réorganiser librement les nœuds.

**Entrées (unités)**

```text
``id`` (str unique) ; ``type`` (voir le module) ; ``label`` (str) ; ``stage`` (entier ou None) ; ``editable_params`` (noms) ; ``position`` (x, y entiers, grille logique).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : donnée de présentation construite par les builders.
```

**Hypothèses**

``position`` est la disposition autoritaire servie au frontend,
qui la rend telle quelle (convention de la docstring du module).

**Limites**

Les noms de paramètres éditables doivent exister dans la spec de la topologie.

**Statuts**

Aucun statut propre : la construction est totale pour des paramètres valides.

**Références**

TODO: à compléter après vérification des sources.

## `class GraphEdge`

Arête d'un graphe de circuit.

À utiliser pour relier deux nœuds du circuit : arête réfrigérante portant le rôle d'état et la clé de débit, ou arête de chaleur/travail portant la clé de flux du résultat. La référence est résolue plus tard par la sérialisation, jamais ici.

**Entrées (unités)**

```text
``id``/``source``/``target``/``kind``/``label`` ; ``source_port``/``target_port`` (ports sémantiques nommés des nœuds extrémités, voir ``NODE_PORTS``) ; ``state_role`` (str ou None, arêtes réfrigérantes) ; ``flow_key`` (str ou None, arêtes chaleur/travail, clé dans les flux du résultat) ; ``mass_flow_key`` (str ou None, clé de débit pour la sérialisation).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : la référence est résolue par la couche de sérialisation.
```

**Hypothèses**

Seules les arêtes réfrigérantes portent un débit massique.

**Limites**

Un rôle inconnu des points d'état serait détecté par les tests de contrat.

**Statuts**

Aucun statut propre.

**Références**

TODO: à compléter après vérification des sources.

## `class Graph`

Graphe complet d'une topologie pour des paramètres donnés.

À utiliser comme résultat complet d'un builder de graphe : identifiant de topologie, paramètres étalés tels quels, et les nœuds et arêtes du circuit. Il ne contient ni physique ni débits résolus, seulement la structure servie au frontend.

**Entrées (unités)**

```text
``topology_id`` (str) ; ``params_echo`` (mapping) ; ``nodes`` et ``edges`` (tuples de GraphNode/GraphEdge).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : assemblage des nœuds et arêtes par les builders.
```

**Hypothèses**

``params_echo`` est recopié, jamais interprété au-delà de n_stages.

**Limites**

Les invariants sont testés par topologie dans les tests de contrat.

**Statuts**

``ValueError`` depuis ``graph_for`` si la topologie est inconnue ou si n_stages est absent/non entier/< 1 (cascades).

**Références**

TODO: à compléter après vérification des sources.

### `def node(self, node_id: str, node_type: str, label: str, x: int, y: int, stage: int | None = None, editable: tuple[str, ...] = ()) -> str`

Ajoute un nœud au graphe en cours de construction.

### `def edge(self, source: str, target: str, kind: str, label: str, source_port: str, target_port: str, state_role: str | None = None, flow_key: str | None = None, mass_flow_key: str | None = None) -> None`

Ajoute une arête entre deux nœuds déjà construits, ports nommés.

### `def refr(self, source: str, target: str, role: str, mass_key: str, source_port: str, target_port: str) -> None`

Ajoute une arête réfrigérante (rôle d'état + clé de débit massique).

### `def utilities(self, evap: str, cond: str, load_xy: tuple[int, int], sink_xy: tuple[int, int]) -> None`

Ajoute les nœuds utilitaires charge et puits de chaleur, aux positions données.

### `def power(self, targets: list[tuple[str, str]], at: tuple[int, int]) -> None`

Ajoute la source électrique en ``at`` et ses arêtes de travail.

### `def build(self) -> Graph`

Fige les nœuds et arêtes accumulés en un Graph immuable (ports té validés).

## `def graph_for(topology_id: str, params: Mapping[str, float]) -> Graph`

Construit le graphe d'une topologie aux paramètres donnés.

À utiliser côté construction de graphe (API ou tests de contrat)
pour obtenir la structure d'un circuit aux paramètres donnés,
sans lancer aucun cycle. Le résultat ne contient ni débits ni
physique : la sérialisation les résoudra ensuite depuis le
Result associé.

**Entrées (unités)**

```text
``topology_id`` (str enregistrée) ; ``params`` (mapping, unités du
contrat ; n_stages entier >= 1 pour les cascades).
```

**Sorties (unités)**

```text
``Graph`` : topology_id, params_echo, nœuds et arêtes du contrat v1.0
(nœuds, arêtes, débits résolus plus tard par la sérialisation).
```

**Équations**

```text
Formules de comptage par topologie dans la docstring du module ;
les arêtes suivent la boucle et les rôles de chaque cycle.
```

**Hypothèses**

Aucune physique n'est recalculée : seules la structure et les références
(state_role, flow_key, mass_flow_key) sont construites.

**Limites**

Sans résultat associé, les débits massiques des arêtes restent à résoudre
(null côté API) ; les positions portent la disposition complète
(voir la convention de la docstring du module).

**Statuts**

``ValueError`` si la topologie est inconnue ou si n_stages est invalide
(erreur de programmation côté API).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
