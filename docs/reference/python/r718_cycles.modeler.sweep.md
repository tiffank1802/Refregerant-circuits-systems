# r718_cycles.modeler.sweep

Module : `backend/r718_cycles/modeler/sweep.py`

<!-- GENERATED:begin -->
## `class SweepSpecError(ValueError)`

Spécification de balayage invalide (jamais une erreur de solveur).

## `def validate_sweep_spec(model: Any, vary: Any, values: Any, conditions: Any = None) -> None`

Valide (modèle, entrée variée, valeurs) avant tout balayage.

Rôle : rejeter tôt (API 422) ce qui rendrait le balayage invalide :
moins d'une ou plus de ``MAX_SWEEP_POINTS`` valeurs non numériques
ou non finies ; entrée variée inconnue ou absente du modèle de base
(paramètre non imposé, spécification absente ou non scalaire).

Entrées (unités) : ``model``/``vary``/``values`` candidats (tout
type accepté, les écarts deviennent ``SweepSpecError``).

Sorties (unités) : aucune ; ``SweepSpecError`` sinon.

## `def run_sweep(model: Mapping[str, Any], vary: Mapping[str, Any], values: Sequence[float], *, catalog: Mapping[str, Any] | None = None, point_timeout_s: float | None = None, time_budget_s: float = DEFAULT_TIME_BUDGET_S, should_cancel: Callable[[], bool] | None = None, on_point: Callable[[dict[str, Any]], None] | None = None, conditions: Mapping[str, Any] | None = None) -> dict[str, Any]`

Balaye une entrée du modèle, point par point, sans jamais le muter.

Rôle : pour chaque valeur, copier profondément le modèle, y poser
l'entrée variée, y injecter le démarrage à chaud du dernier point
``ok`` puis résoudre via ``solve_json_model`` (validation catalogue
comprise). L'annulation et le budget de temps sont examinés entre
les points ; les points restants sont alors ``skipped`` avec la
raison. ``on_point`` est appelé après chaque point (progression
pour les tâches asynchrones de la couche API).

Entrées (unités) : ``model`` JSON (jamais muté) ; ``vary`` validé
par ``validate_sweep_spec`` ; ``values`` en unités SI de l'entrée ;
``conditions`` (SI) requis si ``vary`` est une condition ;
``point_timeout_s`` borne par point ; ``time_budget_s`` budget
total du balayage (secondes).

Sorties (unités) : ``{status, n_points, points}`` où status vaut
``ok`` (tous les points tentés), ``cancelled`` ou ``timeout`` ;
chaque point porte ``{index, value, status, reason, connections,
components, performance}`` — valeurs uniquement si le point est
``ok``, statut explicite sinon (échec ou ``skipped``).

Équations : celles des composants TESPy, via ``solve_json_model`` ;
le démarrage à chaud ne change que les valeurs initiales.

Hypothèses : ``model``/``vary``/``values`` conformes à
``validate_sweep_spec`` (``SweepSpecError`` sinon).

Limites : le temps est examiné entre les points (un point isolé
borne par ``point_timeout_s``) ; le démarrage à chaud ne garantit
pas la convergence, seulement les mêmes solutions une fois convergé.

Statuts : voir Sorties ; aucun nombre hors réponse du solveur.

Références : ``r718_cycles.modeler.json_model.solve_json_model``.
<!-- GENERATED:end -->
