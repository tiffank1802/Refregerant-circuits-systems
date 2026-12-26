# r718_cycles.modeler.conditions

Module : `backend/r718_cycles/modeler/conditions.py`

<!-- GENERATED:begin -->
## `class ConditionsError(ValueError)`

Conditions invalides ou modèle sans adaptateur (jamais un statut de solveur).

## `def supported_templates() -> list[str]`

Noms de templates dotés d'une déclaration de conditions.

## `def template_declaration(name: Any) -> dict[str, Any] | None`

Déclaration sérialisable d'un template (champs, owned, paramètres), ou None.

## `def declarations() -> dict[str, Any]`

Toutes les déclarations de conditions (endpoint ``GET /model/conditions``).

## `def owned_specs(name: Any) -> list[dict[str, str]]`

Spécifications owned d'un template, dérivées de ses règles (ordre des règles).

## `def apply_conditions(model: Any, conditions: Any) -> dict[str, Any]`

Traduit les conditions opératoires en spécifications du modèle.

Rôle : unique point de traduction conditions -> specs ; interprète
la déclaration du template (règles + gardes) sur une copie
profonde — l'entrée n'est jamais mutée — et retourne le modèle
adapté plus les spécifications owned écrites.

Entrées (unités) : ``model`` JSON (mapping, ``name`` désignant un
template déclaré) ; ``conditions`` = champs déclarés du template
en unités SI (``{T_evap_K, T_cond_K, Q_evap_W}`` pour
simple_stage), finis, gardes du template satisfaites.

Sorties (unités) : ``{"model": modèle adapté, "owned": [{connection,
property}]}`` ; ``ConditionsError`` (422 côté API) sinon, sans
modèle partiellement adapté.

Équations : enthalpies de saturation du backend de propriétés
(CoolProp via ``props.py``) pour les débits imposés ; le reste est
imposé tel quel au solveur TESPy — aucun cycle n'est résolu ici.

Hypothèses : la structure du modèle correspond à la déclaration
de son ``name`` (ids de connexions vérifiés, sinon erreur explicite).

Limites : un interpréteur partagé, des déclarations par template ;
les paramètres de composants ne sont jamais écrits ici.

Statuts : ``ConditionsError`` pour toute entrée invalide ; la
convergence physique reste l'affaire du solveur sur le modèle adapté.

Références : ``cycles_tespy/*_ref.py`` (réseaux miroirs) ;
``r718_cycles.props.backend_for_fluid``.
<!-- GENERATED:end -->
