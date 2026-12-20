# Guide développeur

Ce guide regroupe les procédures d'extension du cœur physique, de l'API et de l'interface.

## Ajouter un modèle

Pour ajouter un nouveau modèle de compresseur ou d'éjecteur sans modifier l'API ni la logique du frontend :

1. **Implémenter le protocole** (`CompressorModel` dans `backend/r718_cycles/components/compressor_models.py` ou `EjectorModel` dans `backend/r718_cycles/components/ejector_models.py`), en fonction pure (SI uniquement, aucun import CoolProp direct, aucune valeur de littérature inventée).
2. **Choisir des noms de paramètres distincts** : ne jamais réutiliser le nom d'un paramètre d'un autre modèle si son sens change. Déclarer `depends_on="compressor_model"` (ou `"ejector_model"`) et `active_values=(index,)` sur chaque `ParameterSpec` propre au modèle.
3. **Enregistrer le modèle** dans `COMPRESSOR_MODELS` / `COMPRESSOR_MODEL_ORDER` (ou `EJECTOR_MODELS` / `EJECTOR_MODEL_ORDER`) avec :
   - `id` en anglais (`snake_case`),
   - `index` entier consécutif,
   - `label_fr` en français,
   - `assumptions` et `validity_limits` en français,
   - `validation_status="non validé"` tant qu'aucune comparaison à des données publiées n'a été ajoutée.
4. **Métadonnées d'interface (`backend/api/topology.py`)** : ajouter les nouveaux paramètres dans `_PARAM_META` (libellé, groupe, indicateur `illustrative`) et dans `editable_params` des nœuds concernés de `graphs.py` si souhaité.
5. **Tests et goldens** :
   - ajouter des tests unitaires d'invariants (bilans, bornes, cas `infeasible`) et vérifier la gestion des paramètres inactifs (`Result.warnings`),
   - régénérer `golden_api/`, `golden_http/` (`scripts/make_golden_api.py`, `scripts/make_golden_http.py`), `frontend/src/api/generated.ts` (`npm run gen:types`) et les pages générées (`scripts/gen_*.py`).
6. **Documentation** :
   - créer une page dédiée sous `docs/modeles/` et l'ajouter à `mkdocs.yml`,
   - ajouter une ligne dans `docs/validation.md` avec le statut `non validé`.
