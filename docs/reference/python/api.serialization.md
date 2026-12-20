# api.serialization

Module : `backend/api/serialization.py`

<!-- GENERATED:begin -->
## `def result_to_json(result: Result, conditions: Conditions) -> ResultOut`

Sérialise un Result de cycle en objet du contrat v1.0.

À utiliser pour transformer le Result physique en objet JSON du
contrat v1.0 renvoyé au client. La fonction copie les champs
existants et dérive les flux par étage des débits nommés, sans
jamais recalculer la physique du cycle.

**Entrées (unités)**

```text
``result`` (Result physique) ; ``conditions`` (Conditions : T_evap_K,
T_cond_K en K ; Q_evap_W en W ; T_source_K en K ou None).
```

**Sorties (unités)**

```text
``ResultOut`` : statut, COP (alias COP, 1), puissances et duties (W),
débits nommés (kg/s), points d'état (SI, débit massique par état
ou null aux branchements), listes par étage, diagnostics (SI),
paramètres utilisés et ``flows`` (W, totaux et par étage).
```

**Équations**

```text
Copie des champs existants ; flux par étage = débit d'étage fois
(h_refoulement − h_aspiration) de ses deux états ; Q_int_k.. depuis
les duties d'échangeur existants. Aucun recalcul physique.
```

**Hypothèses**

Les valeurs non finies deviennent null ; en statut non-ok, les champs
numériques sont null et les points d'état sont ceux du Result (vides).

**Limites**

Le débit massique d'un état est null aux rôles de branchement
(cond_outlet du jet de vapeur et du boost) ; les champs par étage
absents restent des listes vides (voir les lacunes connues du contrat).

**Statuts**

Aucune exception propre : toute entrée physique donne un objet sérialisé.

**Références**

TODO: à compléter après vérification des sources.

## `def criteria_to_json(criteria: CriteriaResult) -> CriteriaResultOut`

Sérialise un CriteriaResult en objet du contrat v1.0.

À utiliser pour sérialiser les critères calculés en conservant,
pour chaque valeur absente, la raison de son absence. Les
nombres non finis deviennent null afin que le JSON reste valide
et que le client ne lise jamais un nombre inventé.

**Entrées (unités)**

```text
``criteria`` (CriteriaResult : valeurs en SI ou None, raisons,
avertissements, cop_basis).
```

**Sorties (unités)**

```text
``CriteriaResultOut`` : valeurs nettoyées (NaN/Infini -> null),
raisons filtrées sur les clés nulles, avertissements, cop_basis.
```

**Équations**

```text
Aucune : conversion des non-finis en null seulement.
```

**Hypothèses**

Chaque valeur null conserve sa raison.

**Limites**

Ne recalcule aucun critère.

**Statuts**

Aucune exception propre.

**Références**

TODO: à compléter après vérification des sources.

## `def graph_to_json(graph: Graph, result: Result | None = None) -> GraphOut`

Sérialise un graphe central en résolvant les débits de ses arêtes.

À utiliser pour préparer un graphe à l'affichage en résolvant le
débit massique de chaque arête réfrigérante. Sans Result associé
(graphe demandé seul), tous les débits restent null plutôt que
d'être estimés.

**Entrées (unités)**

```text
``graph`` (Graph de graphs.py : nœuds, arêtes avec state_role,
flow_key et mass_flow_key) ; ``result`` (Result associé, ou None
pour un graphe demandé sans simulation).
```

**Sorties (unités)**

```text
``GraphOut`` : nœuds (id, type, libellé, stage, editable_params,
position) et arêtes (kind, state_role, flow_key,
mass_flow_kg_per_s résolu ou null, label).
```

**Équations**

```text
Débit d'arête = mass_flows[mass_flow_key] (ou motive+suction pour la
clé « total »), null pour les arêtes chaleur/travail.
```

**Hypothèses**

Sans résultat, tous les débits d'arêtes sont null.

**Limites**

Ne recalcule ni ne modifie la structure du graphe.

**Statuts**

Aucune exception propre : les clés inconnues donnent null.

**Références**

TODO: à compléter après vérification des sources.

## `def topology_to_json(topology_id: str)`

Sérialise la TopologySpec d'une topologie.

À utiliser pour renvoyer la description d'une topologie au
client, par exemple pour construire les formulaires de
paramètres. La fonction délègue au builder de spécifications et
ne lance aucune simulation.

**Entrées (unités)**

```text
``topology_id`` (str, clé du registre).
```

**Sorties (unités)**

```text
``TopologySpecOut`` (voir api/topology.py).
```

**Équations**

```text
Aucune : conversion directe du builder de spécifications.
```

**Hypothèses**

Aucune physique n'est évaluée.

**Limites**

Lève ValueError si la topologie est inconnue (via le builder).

**Statuts**

``ValueError`` pour un identifiant inconnu (erreur de programmation).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
