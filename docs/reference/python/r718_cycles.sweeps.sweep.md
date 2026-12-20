# r718_cycles.sweeps.sweep

Module : `backend/r718_cycles/sweeps/sweep.py`

<!-- GENERATED:begin -->
## `class Constraints`

Bornes supérieures optionnelles appliquées après coup.

À utiliser pour déclarer les bornes supérieures optionnelles
appliquées après coup sur un balayage déjà calculé. Un champ
None signifie « sans contrainte » pour cette grandeur, et les
contraintes compresseur ne s'appliquent pas aux cycles sans
compresseur.

**Entrées (unités)**

```text
``max_discharge_temperature_K`` (K), ``max_tip_mach`` (1),
``max_n_wheels_continuous`` (1, compteur continu), et
``max_compressor_suction_volume_m3_per_s_per_kW`` (m3/s/kW) —
tous optionnels (None = sans contrainte).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : appliquées par ``apply_constraints`` (sélection).
```

**Hypothèses**

Une contrainte sur un critère absent (NaN) vaut violation « unknown »,
sauf les contraintes compresseur pour les cycles sans compresseur
(non applicables = satisfaites, voir la sélection).

**Limites**

Le compteur continu (pas l'entier) est contraint pour max_n_wheels.

**Statuts**

``TypeError``/``ValueError`` si un champ n'est pas un nombre fini
(ou <= 0 pour Mach/roues/volume) : erreur de programmation.

**Références**

TODO: à compléter après vérification des sources.

## `def run_sweep(variants: Sequence[Variant], T_evap_K_list: Sequence[float], T_cond_K_list: Sequence[float], Q_evap_W: float, criteria_scenarios: Mapping[str, CriteriaParams], condenser_pinch_K: float, backend: PropertyBackend | None = None) -> pd.DataFrame`

Exécute toutes les variantes sur toute la grille (une ligne par point).

À utiliser pour exécuter une grille complète une seule fois,
sans contrainte, puis réutiliser le DataFrame pour plusieurs
jeux de contraintes et de sélections. Chaque point donne une
ligne, y compris les échecs signalés par statut et raison.

**Entrées (unités)**

```text
``variants`` ; ``T_evap_K_list``/``T_cond_K_list`` (K, listes) ;
``Q_evap_W`` (W) ; ``criteria_scenarios`` : scénarios nommés
(CriteriaParams, T0 remplacé par point) ; ``condenser_pinch_K``
(K, écart, requis) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
DataFrame long (une ligne par variante x T_evap x T_cond, ordre
d'entrée déterministe) : métadonnées, statuts, COP, puissances,
critères en clair et suffixés par scénario, raisons JSON,
avertissements joints ; ``df.attrs['elapsed_s']`` et
``df.attrs['n_evaluations']`` donnent le temps et le nombre
d'évaluations de cycles réellement effectués.
```

**Équations**

```text
Par point : T0_K = T_cond_K - pinch ; free_cooling_possible =
(T0_K <= T_evap_K) ; critères via evaluate_criteria avec le T0 du
point ; lignes courtes T_cond <= T_evap + 1 K en infeasible.
```

**Hypothèses**

Ordre déterministe et résultats déterministes (deux exécutions
identiques) ; le cache backend des propriétés est partagé.

**Limites**

Aucun classement : une ligne par point, les échecs inclus ; la
sélection est un traitement séparé (selection.py).

**Statuts**

Ne lève jamais pour la physique : les points infaisables gardent
status/reason et des critères NaN. ``ValueError`` si les scénarios
n'ont pas le même psi/u_tip (programmation) ; ``TypeError`` si les
listes ne contiennent pas de nombres finis.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
