# api.service

Module : `backend/api/service.py`

<!-- GENERATED:begin -->
## `class SimulationBundle`

Sortie sérialisée d'une simulation (résultat, critères, graphe).

À utiliser comme conteneur intermédiaire entre le calcul
physique et les modèles de réponse HTTP. Il regroupe les trois
sérialisations (résultat, critères éventuels, graphe) sans
porter ni les entrées ni la provenance, qui vivent dans
l'enveloppe HTTP.

**Entrées (unités)**

```text
``result``/``criteria``/``graph`` : objets du contrat v1.0 (SI) ;
``criteria`` est None sans paramètres de critères.
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : assemblage des trois sérialisations.
```

**Hypothèses**

Les objets sont ceux produits par ``_compute`` puis mis en cache.

**Limites**

Ne porte ni les entrées ni la provenance des critères (enveloppe HTTP).

**Statuts**

Aucun statut propre.

**Références**

TODO: à compléter après vérification des sources.

## `class SimulationService`

Exécute les simulations et mémorise les réponses aux requêtes identiques.

À utiliser pour exécuter les simulations de l'API en réponse aux
requêtes HTTP, avec mémorisation des requêtes identiques. Le
cache local borné rend les réponses répétées exactes et
immédiates dans la durée de vie du processus.

**Entrées (unités)**

```text
``cache_size`` (entier >= 0 ; 0 désactive le cache).
```

**Sorties (unités)**

```text
Méthodes ``simulate`` (bundle + indicateur de hit) et compteurs
``hits``/``misses`` (1).
```

**Équations**

```text
Clé de cache : JSON canonique (topologie, conditions, paramètres
triés, critères) ; insertion en fin de file LRU bornée.
```

**Hypothèses**

Le calcul reste déterministe : un hit est exact, jamais périmé
dans la vie du processus.

**Limites**

Cache local au processus : perdu à l'arrêt, non partagé entre processus.

**Statuts**

``simulate`` ne lève que ``ApiError`` 422 pour un graphe non
constructible (paramètres déjà validés en amont normalement).

**Références**

TODO: à compléter après vérification des sources.

### `def simulate(self, topology_id: str, conditions: Conditions, params: dict[str, float], criteria: CriteriaParams | None = None) -> tuple[SimulationBundle, bool]`

Simule un cycle (avec cache) et renvoie bundle et hit/miss.

À utiliser côté routes pour simuler un cycle déjà validé et
savoir si la réponse vient du cache. La méthode ne lève pas pour
un statut physique : infeasible ou out_of_domain sont des
résultats normaux rapportés dans le Result.

**Entrées (unités)**

```text
``topology_id`` (str) ; ``conditions`` (K, W) ; ``params`` (mapping
validé, unités du contrat) ; ``criteria`` (CriteriaParams ou None).
```

**Sorties (unités)**

```text
``(SimulationBundle, cache_hit)`` : résultat/critères/graphe
sérialisés (SI) et booléen d hit de cache.
```

**Équations**

```text
Clé = dump JSON de [topologie, conditions, paramètres triés,
critères] ; calcul délégué à ``_compute`` en cas de miss.
```

**Hypothèses**

Les paramètres sont supposés déjà validés par la couche HTTP.

**Limites**

Un hit ne relance aucun calcul ; un miss calcule hors verrou.

**Statuts**

Aucune exception pour les statuts physiques (ils sont dans le Result).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
