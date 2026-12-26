# r718_cycles.modeler.conditions

Module : `backend/r718_cycles/modeler/conditions.py`

<!-- GENERATED:begin -->
## `class ConditionsError(ValueError)`

Conditions invalides ou modèle sans adaptateur (jamais un statut de solveur).

## `def apply_conditions(model: Any, conditions: Any) -> dict[str, Any]`

Traduit les conditions opératoires en spécifications du modèle.

Rôle : unique point de traduction conditions -> specs ; retourne
le modèle adapté (copie profonde, entrée jamais mutée) et la liste
des spécifications owned écrites par l'adaptateur.

Entrées (unités) : ``model`` JSON (mapping, ``name`` désignant un
adaptateur enregistré) ; ``conditions`` = ``{T_evap_K (K),
T_cond_K (K), Q_evap_W (W)}``, tous finis, ``Q_evap_W > 0`` et
``T_cond_K > T_evap_K`` (au-dessus du point triple du fluide).

Sorties (unités) : ``{"model": modèle adapté, "owned": [{connection,
property}]}`` ; ``ConditionsError`` (422 côté API) sinon, sans
modèle partiellement adapté.

Équations : enthalpies de saturation du backend de propriétés
(CoolProp via ``props.py``) ; le reste est imposé tel quel au
solveur TESPy — aucun cycle n'est résolu ici.

Hypothèses : la structure du modèle correspond à l'adaptateur de
son ``name`` (ids de connexions vérifiés, sinon erreur explicite).

Limites : un adaptateur par famille de modèles livrés ; les
paramètres de composants ne sont jamais écrits ici.

Statuts : ``ConditionsError`` pour toute entrée invalide ; la
convergence physique reste l'affaire du solveur sur le modèle adapté.

Références : ``cycles_tespy.simple_stage_ref`` (réseau miroir) ;
``r718_cycles.props.backend_for_fluid``.
<!-- GENERATED:end -->
