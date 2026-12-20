# api.criteria_inputs

Module : `backend/api/criteria_inputs.py`

<!-- GENERATED:begin -->
## `def resolve_criteria(conditions: Conditions, criteria_params: CriteriaParamsIn | None, preset: PresetRef | None) -> tuple[CriteriaParams | None, CriteriaProvenanceOut | None]`

Résout les paramètres de critères et leur provenance.

À utiliser avant une simulation pour obtenir les paramètres de
critères effectifs et leur provenance (explicites du client ou
preset illustratif nommé). Les deux sources à la fois sont
refusées, et aucune valeur par défaut du serveur n'est jamais
substituée.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``criteria_params`` (modèle de requête ou
None) ; ``preset`` (référence preset+scénario ou None). Les deux
à la fois sont refusés.
```

**Sorties (unités)**

```text
(CriteriaParams ou None, provenance ou None) : explicites tels quels,
ou construits depuis le preset (T0 = T_cond - pinch du preset,
facteur de chaleur du scénario choisi).
```

**Équations**

```text
Preset : T0_K = T_cond_K - condenser_pinch_K ; les autres nombres
viennent du preset illustratif (jamais de défaut du serveur).
```

**Hypothèses**

Les valeurs explicites du client ont une provenance illustrative
inconnue (None) : le serveur ne peut pas les certifier sourcées.

**Limites**

Ne lit que le preset nommé ; ne touche jamais au cœur physique.

**Statuts**

``ApiError`` 422 si les deux sources sont données ou si les nombres
explicites sont hors domaine ; 404 si preset/scénario inconnus.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
