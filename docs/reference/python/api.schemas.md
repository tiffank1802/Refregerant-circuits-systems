# api.schemas

Module : `backend/api/schemas.py`

<!-- GENERATED:begin -->
## `def unit_field(unit: str, default: Any = _REQUIRED, **kwargs: Any) -> Any`

Fabrique un champ pydantic portant son unité dans json_schema_extra.

À utiliser dans les modèles pydantic pour déclarer un champ en portant son unité dans json_schema_extra, conformément au contrat v1.0. La fabrique applique le défaut fourni ou l'exigence du champ, sans calculer aucune valeur.

**Entrées (unités)**

```text
``unit`` (str, unité du contrat) ; ``default`` (valeur par défaut ou état requis) ; ``**kwargs`` transmis à ``Field``.
```

**Sorties (unités)**

```text
Un ``Field`` pydantic avec ``json_schema_extra={"unit": unit}``.
```

**Équations**

```text
Aucune : métadonnée d'annotation uniquement.
```

**Hypothèses**

Le texte de l'unité est recopié tel quel ; sa validité est testée contre les tables d'unités.

**Limites**

Ne valide pas la chaîne d'unité ni le défaut fourni.

**Statuts**

Aucun statut propre : un mauvais appel est une erreur de programmation.

**Références**

TODO: à compléter après vérification des sources.

## `class ConditionsIn(_Model)`

SI operating conditions (contract v1.0).

## `class ParameterSpecOut(_Model)`

One topology parameter as described to the UI.

## `class DynamicParameterSpecOut(_Model)`

## `class TopologySpecOut(_Model)`

## `class StatePointOut(_Model)`

## `class FlowsOut(_Model)`

Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
Q_int_k_W) are additive extras allowed here.

## `class ResultOut(_Model)`

## `class CriteriaResultOut(_Model)`

## `class PositionOut(_Model)`

## `class NodeOut(_Model)`

## `class EdgeOut(_Model)`

## `class GraphOut(_Model)`

## `class IllustrativeValue(_Model)`

A numeric input that is NOT a literature value (source stays null).

## `class PresetCriteriaOut(_Model)`

## `class PresetOut(_Model)`
<!-- GENERATED:end -->
