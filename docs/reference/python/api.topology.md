# api.topology

Module : `backend/api/topology.py`

<!-- GENERATED:begin -->
## `def build_topology_spec(topology_id: str) -> TopologySpecOut`

Construit la TopologySpec d'une topologie enregistrée.

À utiliser côté API pour exposer les métadonnées d'une topologie
au client (paramètres, défauts, bornes, groupe illustrative). La
conversion lit uniquement le registre physique : aucun preset
n'est lu et aucun cycle n'est calculé.

**Entrées (unités)**

```text
``topology_id`` (str, clé du registre TOPOLOGIES).
```

**Sorties (unités)**

```text
``TopologySpecOut`` : id, libellé, description, family, paramètres
(unités du contrat, défauts et bornes du registre), paramètres
dynamiques des cascades, conditions utilisées.
```

**Équations**

```text
Aucune équation : conversion des métadonnées du registre.
```

**Hypothèses**

Les efficacités et facteurs sans source sont marqués illustrative
avec source null (règle 12) ; seul un défaut définitoire est permis.

**Limites**

Ne lit aucun preset et ne calcule aucun cycle.

**Statuts**

``ValueError`` si la topologie est inconnue ou sans entrée de famille
(erreur de programmation : toute topologie doit être déclarée).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
