# r718_cycles.sweeps.selection

Module : `backend/r718_cycles/sweeps/selection.py`

<!-- GENERATED:begin -->
## `def apply_constraints(df: pd.DataFrame, constraints: Constraints | None = None) -> pd.DataFrame`

Applique des bornes supérieures et calcule faisabilité par ligne.

À utiliser pour appliquer un jeu de contraintes à un balayage
déjà calculé, sans relancer aucun cycle. Le résultat alimente
les colonnes violations/feasible consommées par la sélection et
le seuil de rentabilité contraint.

**Entrées (unités)**

```text
``df`` (balayage) ; ``constraints`` (Constraints ou None = aucune).
```

**Sorties (unités)**

```text
Copie du DataFrame avec ``violations`` (liste de noms de contraintes
violées, ``<champ>=unknown`` si le critère requis est absent) et
``feasible`` (bool : statut ok et aucune violation).
```

**Équations**

```text
Pour chaque contrainte active : valeur > limite => violation ;
valeur NaN => violation unknown, sauf grandeurs compresseur sur
cycle sans compresseur (non applicables = satisfaites).
```

**Hypothèses**

Les contraintes compresseur ne s'appliquent que si has_compressor.

**Limites**

Ne modifie pas le DataFrame d'entrée (copie).

**Statuts**

Aucune exception propre : les absences deviennent des violations.

**Références**

TODO: à compléter après vérification des sources.

## `def compute_breakeven(df: pd.DataFrame, scenarios: Mapping[str, CriteriaParams], constraints: Constraints | None = None) -> pd.DataFrame`

Ajoute les colonnes de seuil de rentabilité de la chaleur, par scénario.

À utiliser après un balayage pour valoriser la chaleur : elle
compare chaque variante thermique/hybride à la meilleure
électrique faisable au même point, sous contrainte puis sans
contrainte. Le signe du seuil dit si la variante peut gagner,
même avec une chaleur gratuite.

**Entrées (unités)**

```text
``df`` (balayage, avec electric_power_W, thermal_input_power_W et les
colonnes primary_energy_W__<scénario>) ; ``scenarios`` (noms ->
CriteriaParams, seul pe_el est lu) ; ``constraints`` optionnel
pour la référence contrainte.
```

**Sorties (unités)**

```text
Copie avec, par scénario : ``pe_heat_breakeven__<s>`` (1 ou NaN),
``wins_with_free_heat__<s>`` (bool), ``breakeven_reason__<s>`` (str),
les mêmes colonnes suffixées ``_unconstrained``, et
``electric_feasible_under_constraints`` (bool par point).
```

**Équations**

```text
PE_ref = min énergie primaire électrique faisable (égalité : nom) ;
pe_heat_breakeven = (PE_ref - P_el*pe_el)/Q_gen ;
wins_with_free_heat = (P_el*pe_el < PE_ref). La version
unconstrained ignore les contraintes pour la référence.
```

**Hypothèses**

Sans contrainte passée, la faisabilité vient de la colonne du
DataFrame si présente, sinon du seul statut ok.

**Limites**

Négatif = ne gagne jamais, même avec chaleur gratuite ; NaN si pas
de référence électrique ou pas de Q_gen > 0 (raison dans la colonne).

**Statuts**

Aucune exception propre : les cas indisponibles sont NaN + raison.

**Références**

TODO: à compléter après vérification des sources.

## `def select_best(df: pd.DataFrame, criterion: str, scenario: str | None = None, constraints: Constraints | None = None, restrict_basis: str | Sequence[str] | None = None, parsimony_tol: float | None = None, complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER, maximize: bool | None = None) -> pd.DataFrame`

Meilleure variante faisable par point de grille, pour un critère.

À utiliser pour choisir, par point de grille, la meilleure
variante faisable selon un critère et un scénario, avec ou sans
parcimonie. Le sens d'optimisation est explicite ou déduit des
critères de coût connus ; les égalités sont départagées
alphabétiquement.

**Entrées (unités)**

```text
``df`` (balayage) ; ``criterion`` (str) et ``scenario`` (str ou None) :
colonne préférée ``<criterion>__<scenario>`` sinon ``<criterion>`` ;
``constraints`` optionnel (réappliqué ici) ; ``restrict_basis``
(str ou séquence, bases COP autorisées) ; ``parsimony_tol`` (1 ou
None) et ``complexity_order`` ; ``maximize`` (bool ou None = auto :
minimisation pour n_wheels*, volumes, température de refoulement
et primary_energy_W).
```

**Sorties (unités)**

```text
DataFrame une ligne par point : winner, winner_basis, value,
runner_up, runner_up_value, margin (relatif, signé selon le sens),
n_feasible, free_cooling_possible, parsimonious_winner/basis/value,
parsimony_applied, n_compression_stages (du choix parcimonieux).
```

**Équations**

```text
Tri : valeur dans le sens choisi, puis nom alphabétique.
Marge relative : (meilleur - dauphin)/|meilleur| en maximisation,
(dauphin - meilleur)/|meilleur| en minimisation ; NaN sans dauphin
ou si le meilleur vaut 0. Parcimonie : éligibles si la valeur est à
tolérance inclusive du meilleur (max : >= meilleur - tol*|meilleur| ;
min : <= meilleur + tol*|meilleur|), puis le plus simple selon
complexity_order (défaut has_heat_input, n_ejectors,
n_compression_stages — choix de modélisation réordonnable), puis la
meilleure valeur dans le sens choisi, puis le nom alphabétique.
```

**Hypothèses**

Les NaN de critère sont exclus ; les contraintes passées sont
réappliquées (la colonne feasible stockée n'est crue que sans
argument constraints).

**Limites**

Aucun classement inter-bases implicite : restreindre avec
restrict_basis pour comparer des familles séparément.

**Statuts**

``KeyError`` si la colonne du critère (suffixée ou non) n'existe pas ;
``ValueError``/``TypeError`` si parsimony_tol est invalide ou si
complexity_order nomme un champ inconnu (programmation).

**Références**

TODO: à compléter après vérification des sources.

## `def best_per_family(df: pd.DataFrame, criterion: str, scenario: str | None = None, constraints: Constraints | None = None, parsimony_tol: float | None = None, complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER, maximize: bool | None = None) -> pd.DataFrame`

Meilleure variante par point de grille et par famille de base COP.

À utiliser quand le classement doit rester dans chaque famille
de base COP : elle rejoue la sélection séparément pour electric,
thermal et hybrid. Aucun gagnant inter-familles n'est produit,
conformément à la règle de non-classement entre bases.

**Entrées (unités)**

```text
``df``, ``criterion``, ``scenario``, ``constraints`` : comme
``select_best`` ; ``parsimony_tol``/``complexity_order``/``maximize``
transmis tels quels.
```

**Sorties (unités)**

```text
Concaténation des sélections par famille, avec colonne ``cop_basis``
(electric, hybrid, thermal — ordre alphabétique déterministe).
```

**Équations**

```text
Celles de ``select_best``, appliquées séparément par famille.
```

**Hypothèses**

Chaque famille conserve son propre gagnant (jamais de classement
entre bases).

**Limites**

Sans candidat faisable dans une famille : ligne avec winner None.

**Statuts**

Celles de ``select_best``.

**Références**

TODO: à compléter après vérification des sources.

## `def smallest_feasible_limits(df: pd.DataFrame, wheel_limits: Sequence[float], discharge_limits_K: Sequence[float]) -> pd.DataFrame`

Plus petites limites simples rendant une variante électrique faisable.

À utiliser pour cartographier, par point de grille, la plus
petite limite (roues ou température de refoulement) qui rend au
moins une variante électrique faisable. Chaque dimension est
testée seule, jamais combinée à l'autre.

**Entrées (unités)**

```text
``df`` (balayage) ; ``wheel_limits`` (1) et ``discharge_limits_K``
(K) : listes de limites testées en croissant, séparément.
```

**Sorties (unités)**

```text
DataFrame par point : ``smallest_max_n_wheels_continuous`` (1 ou NaN)
et ``smallest_max_discharge_temperature_K`` (K ou NaN).
```

**Équations**

```text
Pour chaque dimension seule : première limite L telle qu'au moins une
variante électrique ok ait le critère <= L (présent requis).
```

**Hypothèses**

Sensibilité à une contrainte à la fois (pas de combinaison conjointe).

**Limites**

NaN si aucune limite listée ne suffit, ou aucun critère présent.

**Statuts**

Aucune exception propre.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
