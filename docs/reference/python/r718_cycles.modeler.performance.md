# r718_cycles.modeler.performance

Module : `backend/r718_cycles/modeler/performance.py`

<!-- GENERATED:begin -->
## `def validate_performance(performance: Any, known: Mapping[str, Mapping[str, Any]], add: Any) -> None`

Contrôle la spécification ``performance`` d'un modèle candidate.

Rôle : vérifier la structure des indicateurs (liste bornée, ids
uniques), l'existence des composants nommés et la présence des
grandeurs dans les paramètres du catalogue du type du composant,
ainsi que des signes ±1. Appelé par ``validate_model`` ; module
séparé pour le budget de lignes de ``validation.py``.

Entrées (unités) : ``performance`` (donnée candidate, tout type) ;
``known`` : ``id -> {entry, constructor}`` de la validation des
composants ; ``add`` : collecteur d'erreurs plafonné.

Sorties (unités) : aucune ; erreurs structurées via ``add``.

## `def compute_performance(model: Mapping[str, Any], comp_values: Mapping[str, Any]) -> dict[str, float | None]`

Calcule les indicateurs définis par le modèle sur des valeurs résolues.

Rôle : numérateur / somme du dénominateur par indicateur ; ``None``
si un terme manque ou n'est pas fini, si le dénominateur est nul
ou si le ratio n'est pas fini. Le modèle est supposé validé ;
toute entrée malformée est ignorée plutôt que de lever.

Entrées (unités) : ``model`` (mapping JSON) ; ``comp_values`` :
``composant -> {paramètre: valeur SI résolue | None}``.

Sorties (unités) : ``{id d'indicateur: valeur | None}`` dans
l'ordre de définition ; vide si le modèle ne définit rien.
<!-- GENERATED:end -->
