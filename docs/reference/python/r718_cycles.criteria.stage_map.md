# r718_cycles.criteria.stage_map

Module : `backend/r718_cycles/criteria/stage_map.py`

<!-- GENERATED:begin -->
## `class StageSpec`

Un étage de compression : rôles d'entrée/sortie et clé de débit.

À utiliser dans la carte des étages pour décrire un compresseur
: les deux rôles bornent son travail massique (h_sortie −
h_entrée) et la clé de débit donne son débit massique. Les
cascades génèrent ces fiches par boucle plutôt que de les
déclarer une à une.

**Entrées (unités)**

```text
``inlet_role``/``discharge_role`` (str, rôles du contrat) ;
``flow_key`` (str dans mass_flows, ou None = débit primaire du Result).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : données de correspondance seulement.
```

**Hypothèses**

Les rôles existent dans les résultats du cycle concerné (testé).

**Limites**

Pour les cascades, les rôles sont générés par ``stage_specs_for``
selon le nombre d'étages présent dans le résultat.

**Statuts**

Aucun statut propre : ``stage_specs_for`` renvoie (None, raison)
quand la topologie n'a pas de compresseur ou pas d'entrée.

**Références**

TODO: à compléter après vérification des sources.

## `class TopologyStages`

Disposition des compresseurs d'une topologie.

À utiliser pour déclarer, par topologie, soit la liste fixe de
ses étages, soit le générateur de rôles des cascades, soit le
marqueur explicite d'absence de compresseur. Le test
d'exhaustivité sur TOPOLOGIES garantit qu'aucune topologie n'est
oubliée.

**Entrées (unités)**

```text
``kind`` (fixed / n_flash / n_intercooler / none) ; ``stages``
(tuple de StageSpec, pour le cas fixe) ; ``reason`` (str ou None,
pour le cas sans compresseur).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : données de correspondance seulement.
```

**Hypothèses**

``steam_jet_single`` est explicitement « none » (pas de compresseur,
seulement une pompe).

**Limites**

Les cascades n'ont pas de liste fixe : leurs rôles sont générés.

**Statuts**

Aucun statut propre.

**Références**

TODO: à compléter après vérification des sources.

## `def stage_specs_for(result: Result) -> tuple[tuple[StageSpec, ...] | None, str | None]`

Spécifications des étages de compression d'un résultat donné.

À utiliser côté critères pour retrouver, sur un Result donné,
les couples entrée/sortie de chaque compresseur et leur débit.
Pour les cascades, le nombre d'étages est lu dans les rôles
numérotés présents plutôt que depuis les paramètres.

**Entrées (unités)**

```text
``result`` (Result d'un cycle, états en SI).
```

**Sorties (unités)**

```text
``(specs, None)`` : tuple de StageSpec (rôles + clé de débit) ; ou
``(None, raison)`` si pas de compresseur ou topologie absente de la carte.
```

**Équations**

```text
Pour les cascades : le nombre d'étages est lu dans les rôles
``comp{k}_discharge`` présents ; entrée du compresseur k :
`evap_outlet` (k=1) ou `tank{k-1}_vapor_out` (flash) /
`intercooler{k-1}_outlet` (intercooler) ; débit ``m{k}``.
```

**Hypothèses**

Les rôles et clés suivent la convention des cycles (contrat v1.0).

**Limites**

Une topologie future sans entrée ici renvoie une raison explicite
plutôt qu'un travail inventé.

**Statuts**

``(None, raison)`` pour une topologie sans compresseur, absente de la
carte, ou sans rôle numéroté dans le résultat.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
