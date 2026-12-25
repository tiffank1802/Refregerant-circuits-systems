# Modules internes

<!-- GENERATED:begin -->
Introduction : modules privés (préfixe ``_``) regroupés ici ; leurs définitions publiques sont documentées comme les autres.

## api

## r718_cycles

## r718_cycles._graph_c1_tespy

## `def build_c1_return_pump_tespy_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any`

Construit le graphe du cycle ``c1_return_pump_tespy`` (13 nœuds, 17 arêtes).

À utiliser depuis ``r718_cycles.graphs`` pour produire la description
structurelle complète du cycle C1 TESPy V2 (évaporateur, détendeur,
éjecteur TESPy, séparateur, compresseur, pompe de retour, mélangeur,
condenseur, diviseur, pompe motrice et utilités), avec les 12 points
d'état contigus 1..12 portés chacun par une arête réfrigérante unique.

**Entrées (unités)**

```text
``builder_cls`` (classe ``_Builder`` de ``graphs.py``) ;
``params`` (mapping des paramètres de la simulation).
```

**Sorties (unités)**

```text
``Graph`` (nœuds et arêtes conformes au contrat JSON, sans physique).
```

**Équations**

```text
Conservation exacte de la masse à chaque nœud réfrigérant :
évaporateur (suction), éjecteur (suction + motive = ejector_total),
séparateur (ejector_total = compressor + return_liquid), compresseur
(compressor), pompe de retour (return_liquid), mélangeur/condenseur
(compressor + return_liquid = condenser), diviseur (condenser =
motive + suction), pompe motrice (motive) et détendeur (suction).
```

**Hypothèses**

Les 12 points d'état de ``c1_return_pump_tespy`` sont tous portés par
une arête réfrigérante (aucun rôle interne) ; chaque compresseur et
pompe reçoit une arête de travail depuis ``power_source``.

**Limites**

Les positions portent la disposition complète (convention de
``graphs.py``) : boucle fermée condenseur en haut, évaporateur en
bas, compression à droite vers le haut, détente à gauche.

**Statuts**

Aucune exception propre : construction déterministe.

**Références**

``cycles_tespy/c1_return_pump.py`` ; ``cycles_tespy/c1_states.py``.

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

## r718_cycles.cycles._cycle_spec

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

## r718_cycles.cycles._ejector_expansion_elbel

## `def run_ejector_expansion_elbel(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ``ejector_expansion`` avec le composant ``Elbel0DEjector``.

À utiliser lorsque ``ejector_model = 1`` sur ``ejector_expansion`` pour
résoudre le cycle de détente à éjecteur avec la corrélation 0D d'Elbel
en forme produit, la fermeture du séparateur et la garde de seconde loi,
en renvoyant un ``Result`` conforme au contrat JSON.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
``eta_elbel`` (1 dans [0, 1], requis), ``ejector_model`` (= 1) ;
``backend`` optionnel (``PropertyBackend``).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance compresseur (W),
``Q_cond`` (W), débits (kg/s), 9 points d'état contigus 1..9 et
diagnostics (w, p_d, lift, x_sep, n_roots, compressor_power_W) ;
hors ``ok``, tous les champs numériques sont ``None`` (règle n°5).
```

**Équations**

```text
Forme produit d'Elbel 0D ``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s) = 0``
(cohérente avec ``Elbel0DEjector.model_pressure_func``) ; garde de seconde
loi ``(1+w)*s_out >= s_m + w*s_s`` ; fermeture séparateur ``x_sep(w) = 1/(1+w)`` ;
bilans ``Q_evap = m_s*(h_1 - h_8)``, ``W = m_m*(h_2 - h_7)``,
``Q_cond = m_m*(h_2 - h_3)``.
```

**Hypothèses**

Composant ``Elbel0DEjector`` du registre ``TESPY_EJECTOR_COMPONENTS`` ;
liquide moteur saturé à ``T_cond`` ; vapeur aspirée saturée à ``T_evap`` ;
séparation complète ; détente isenthalpique ; compresseur à ``eta_is``
constant ; pas d'aires de sections 1D pour Elbel 0D.

**Limites**

Pas de géométrie 1D de tuyère (sections non calculées, rapportées nulles
dans les critères avec raison explicite) ; flashing hors équilibre non
modélisé.

**Statuts**

``ok``, ``infeasible`` (paramètre manquant/invalide, violation de seconde
loi ou absence de racine faisable), ``out_of_domain`` (sous le point
triple ou erreur ``PropertyBackend``) ; ``TypeError`` pour mauvais type.

**Références**

``components/ejector_tespy/elbel_0d.py`` ; Elbel & Hrnjak (2008),
``# TODO: verify source`` ; ``docs/ejector_model.md`` (E19).

## r718_cycles.cycles._param_specs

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

## r718_cycles.cycles._specs_ejector_tespy

## `def ejector_expansion_ejector_parameters() -> tuple[ParameterSpec, ...]`

Déclare le sélecteur ``ejector_model`` et ses paramètres pour ``ejector_expansion``.

À utiliser dans ``cycles/__init__.py`` pour exposer à la fois le modèle
HEM 1D TESPy par défaut (``ejector_model = 0``) et le composant TESPy
``Elbel0DEjector`` (``ejector_model = 1``), avec marquage explicite des
paramètres actifs/inactifs via ``depends_on`` et ``active_values``.

**Entrées (unités)**

```text
Aucune.
```

**Sorties (unités)**

```text
Tuple de ``ParameterSpec`` (``ejector_model``, ``eta_nozzle``,
``eta_mix``, ``eta_diffuser``, ``eta_elbel``).
```

**Équations**

```text
Aucune : métadonnées déclaratives du contrat.
```

**Hypothèses**

Le choix par défaut ``ejector_model = 0`` correspond au modèle HEM 1D
historique (mêmes équations, composant TESPy adossé au modèle maison).

**Limites**

Aucune valeur numérique par défaut pour les rendements requis (``None``).

**Statuts**

Aucun : construction déterministe.

**Références**

``cycles/ejector_expansion.py`` ; ``cycles/_ejector_expansion_elbel.py``.

## r718_cycles.cycles._topologies

## r718_cycles.cycles_tespy

## r718_cycles.modeler

## r718_cycles.optimization

## r718_cycles.sweeps
<!-- GENERATED:end -->
