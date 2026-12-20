# api.validation

Module : `backend/api/validation.py`

<!-- GENERATED:begin -->
## `def validate_params(topology_id: str, params: Mapping[str, float | None], max_n_stages: int) -> dict[str, float]`

Valide les paramètres d'une requête contre la TopologySpec.

À utiliser à la frontière HTTP, avant toute simulation, pour
rejeter les paramètres de requête malformés ou hors bornes
déclarées. Elle ne juge jamais la faisabilité physique, qui
dépend des conditions et reste du ressort du cycle.

**Entrées (unités)**

```text
``topology_id`` (str) ; ``params`` (mapping nom -> nombre ou None) ;
``max_n_stages`` (entier, garde de ressource). Les entrées None
sont ignorées ; les clés dynamiques ``P_int_{k}_Pa`` ne sont
acceptées que pour les cascades.
```

**Sorties (unités)**

```text
Dict des paramètres convertis en float (unités du contrat),
dans l'ordre fourni, sans les entrées None.
```

**Équations**

```text
Bornes inclusives des ParameterSpec ; n_stages entier et <= max_n_stages ;
clés dynamiques strictement positives (la stricte croissance est
jugée par le cycle, pas ici).
```

**Hypothèses**

La spec est construite par ``build_topology_spec`` (source unique).

**Limites**

Ne calcule aucun cycle et ne juge aucune faisabilité physique.

**Statuts**

``ApiError`` 404 unknown_topology ; 422 unknown_parameter /
validation_error / out_of_bounds / missing_parameter, avec le champ
``params.<nom>`` concerné.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
