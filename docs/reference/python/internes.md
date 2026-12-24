# Modules internes

<!-- GENERATED:begin -->
Introduction : modules privés (préfixe ``_``) regroupés ici ; leurs définitions publiques sont documentées comme les autres.

## api

## r718_cycles

## r718_cycles._graphs_open

## `def build_open_base_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Graphe du cycle ouvert à contact direct (SERENADE fig. 7).

## `def build_open_ejector_evap_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Graphe du cycle ouvert avec éjecteur côté évaporateur (SERENADE fig. 10).

## `def build_open_ejector_evap_two_stage_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Graphe du cycle ouvert éjecteur évaporateur + bi-étagé intercooler (SERENADE fig. 12).

## `def build_open_ejector_evap_cond_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Graphe du cycle ouvert avec éjecteurs évaporateur et condenseur (SERENADE fig. 11).

## `def build_open_ejector_expansion_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Graphe du cycle ouvert avec éjecteur en lieu et place du détendeur (SERENADE fig. 13).

## `def open_graph_builders(builder_cls: type[Any]) -> dict[str, Callable[[Mapping[str, float]], Any]]`

Retourne la table des builders de graphes des cycles ouverts.

## r718_cycles.components

## r718_cycles.components.ejector_tespy

## r718_cycles.criteria

## r718_cycles.cycles

## `class CycleSpec`

Enregistrement d'une topologie dans le registre TOPOLOGIES.

À utiliser pour déclarer une topologie dans le registre TOPOLOGIES : identité, fonction de cycle et métadonnées des paramètres en un seul enregistrement. L'API et le frontend lisent ce registre sans jamais être modifiés lors de l'ajout d'un cycle (règle 7).

**Entrées (unités)**

```text
``topology_id`` (str) ; ``label`` (str) ; ``description`` (str) ; ``run`` (callable Conditions, params -> Result) ; ``parameters`` (tuple de ParameterSpec : noms, unités SI, défauts éventuels et bornes).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen), stocké dans ``TOPOLOGIES`` sous la clé ``topology_id``.
```

**Équations**

```text
Aucune : donnée déclarative du registre.
```

**Hypothèses**

Chaque fonction de cycle suit la signature canonique et renvoie un Result avec statut ; les paramètres sans défaut sont requis (pas de valeur de littérature inventée).

**Limites**

Le registre est l'unique endroit où une topologie se déclare ; un CycleSpec incomplet serait détecté par les tests de contrat.

**Statuts**

Aucun statut propre : la construction est totale pour des champs valides.

**Références**

TODO: à compléter après vérification des sources.

## r718_cycles.cycles._roots

## `class RootScanResult`

Résultat d'un balayage de racines en w.

Porte les racines trouvées, leur nombre et le coût de la recherche.

**Entrées (unités)**

```text
``roots`` (tuple de float, rapports w sans dimension) ;
``n_valid``/``n_scan``/``total_iterations`` (comptages, 1).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen) ; ``roots`` trié croissant.
```

**Équations**

```text
Aucune : produit de ``find_log_roots``.
```

**Hypothèses**

Les racines sont dédoublonnées à 1e-7 près en ln(w).

**Limites**

Une racine située entièrement dans une zone invalide du résidu
n'est pas détectée (pas de bracket à travers un trou).

**Statuts**

Aucun : conteneur de résultats, y compris vide (aucune racine).

**Références**

TODO: à compléter après vérification des sources.

## `def find_log_roots(residual: Callable[[float], float | None], w_min: float = 0.001, w_max: float = 10.0, n_scan: int = 40, rel_tol: float = 1e-10, max_iter: int = 200) -> RootScanResult`

Cherche toutes les racines d'un résidu en w par balayage + bissection.

Évalue le résidu sur une grille logarithmique, encadre les changements
de signe entre points valides adjacents et affine chaque bracket.

**Entrées (unités)**

```text
``residual`` : fonction w (1, > 0) -> résidu (unité du résidu de
l'appelant) ou None si le point est exclu ; ``w_min``/``w_max`` (1) ;
``n_scan`` (1) ; ``rel_tol`` (1, largeur d'arrêt en ln(w)) ;
``max_iter`` (1).
```

**Sorties (unités)**

```text
``RootScanResult`` : racines ``w`` (1), points valides et itérations
de bissection au total (1).
```

**Équations**

```text
Grille : w_i = exp(ln(w_min) + i·(ln(w_max) − ln(w_min))/(n_scan+1)),
i = 1..n_scan (la moyenne géométrique est donc un point de grille
quand n_scan est impair). Bissection en ln(w) jusqu'à largeur
``rel_tol`` ou ``max_iter`` itérations par bracket.
```

**Hypothèses**

Le résidu est continu sur les zones valides ; un point médian invalide
rétrécit la borne haute (heuristique documentée) ; un résidu nul exact
sur la grille compte comme une racine et supprime les brackets voisins.

**Limites**

Une racine uniquement dans une zone invalide n'est pas trouvée ;
les racines plus proches que 1e-7 en ln(w) sont fusionnées.

**Statuts**

Aucun statut propre : les points invalides sont ceux que le résidu
déclare ``None`` ; l'appelant décide du statut final.

**Références**

TODO: à compléter après vérification des sources.

## r718_cycles.cycles_tespy

## r718_cycles.optimization

## r718_cycles.sweeps
<!-- GENERATED:end -->
