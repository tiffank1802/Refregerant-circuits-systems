# r718_cycles.criteria.core

Module : `backend/r718_cycles/criteria/core.py`

<!-- GENERATED:begin -->
## `class CriteriaParams`

Paramètres d'entrée des critères (tous requis, sans défaut).

À utiliser pour fixer explicitement tous les choix de
comparaison (référence T0, facteurs d'énergie primaire, psi,
vitesse de pointe) avant d'appeler evaluate_criteria. Aucune de
ces valeurs n'a de défaut : l'appelant assume ses hypothèses,
qui sont rapportées telles quelles.

**Entrées (unités)**

```text
``T0_K`` (K, température de référence/puits) ;
``primary_energy_per_electric`` (1, > 0) et
``primary_energy_per_heat`` (1, >= 0 ; 0 = chaleur gratuite) ;
``tip_speed_m_per_s`` (m/s, > 0) ; ``work_coefficient`` psi (1,
dans (0, 1]) ; ``heat_source_temperature_K`` (K ou None, calculé
depuis T_gen du résultat s'il est None et s'il y a de la chaleur).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen), champs en float finis (SI).
ILLUSTRATIVE (choix de l'appelant, pas des valeurs de littérature) :
T0_K, les deux facteurs d'énergie primaire, tip_speed_m_per_s et
work_coefficient. heat_source_temperature_K est une donnée
physique du scénario, pas une constante universelle.
```

**Équations**

```text
Aucune : conteneur de paramètres validé par ``__post_init__``.
```

**Hypothèses**

Les valeurs invalides sont des erreurs de programmation (voir Statuts) ;
la faisabilité physique est jugée par ``evaluate_criteria`` critère
par critère, jamais par exception.
ILLUSTRATIVE : T0_K, primary_energy_per_electric,
primary_energy_per_heat, tip_speed_m_per_s, work_coefficient.

**Limites**

Ne porte ni scénario nommé ni conversion d'unités d'affichage.

**Statuts**

``TypeError`` si un champ n'est pas un nombre réel (booléens inclus) ;
``ValueError`` si non fini ou hors domaine (pe_elec <= 0, pe_heat < 0,
tip_speed <= 0, psi hors (0, 1], températures <= 0).

**Références**

TODO: à compléter après vérification des sources.

## `class CriteriaResult`

Valeurs des critères pour un résultat de cycle.

À utiliser pour lire les valeurs des critères sans jamais
confondre absence et zéro : chaque None est accompagné d'une
raison dans ``reasons``. Le champ ``cop_basis`` rappelle la base
du résultat évalué pour empêcher tout classement entre bases
différentes.

**Entrées (unités)**

```text
``values`` (critère -> nombre ou None), ``reasons`` (critère ->
raison, pour chaque valeur None), ``warnings`` (tuple de str),
``cop_basis`` (str : electric/thermal/hybrid, recopié du résultat).
```

**Sorties (unités)**

```text
Même objet immuable ; ``values`` contient toutes les clés de
``_VALUE_KEYS`` en unités SI (voir ``evaluate_criteria``).
```

**Équations**

```text
Définies par ``evaluate_criteria`` (formules en docstring de module).
```

**Hypothèses**

Un ``None`` a toujours une raison dans ``reasons`` ; les COPs de bases
différentes ne sont jamais classés les uns contre les autres.

**Limites**

Ne porte ni le résultat source ni les paramètres d'entrée (pour la
provenance complète, voir le preset et ses champs illustratifs).

**Statuts**

Aucun statut propre : en résultat non-ok, toutes les valeurs sont
None avec la raison du cycle.

**Références**

TODO: à compléter après vérification des sources.

## `def evaluate_criteria(result: Result, conditions: Conditions, params: CriteriaParams, backend: PropertyBackend | None = None) -> CriteriaResult`

Évalue les critères de comparaison pour un résultat de cycle.

À utiliser pour comparer des cycles de bases différentes sur des
critères communs (exergie, énergie primaire) ou pour
dimensionner grossièrement leurs compresseurs. La fonction ne
recalcule aucun cycle : elle lit le Result et les conditions
fournis, et répond None avec une raison pour tout critère non
applicable.

**Entrées (unités)**

```text
``result`` (Result d'un cycle) ; ``conditions`` (T_evap_K, T_cond_K en
K ; Q_evap_W en W) ; ``params`` (CriteriaParams : T0_K en K,
facteurs d'énergie primaire (1), tip_speed_m_per_s (m/s),
work_coefficient psi (1), heat_source_temperature_K (K ou None)) ;
``backend`` optionnel (défaut : backend partagé).
```

**Sorties (unités)**

```text
``CriteriaResult`` : valeurs absolues en W (exergies, énergie
primaire), J/kg (travail massique total), K (température de
refoulement) et 1 (rapports) ; valeurs par kW de froid : débits
volumiques (m3/s par kW) et aires éjecteur (m2 par kW) ; raisons
pour chaque None, avertissements, ``cop_basis`` recopiée.
```

**Équations**

```text
(Q_evap = conditions.Q_evap_W ; les valeurs absolues sont en W,
les volumes et aires sont par kW de froid) :
exergie du froid = Q_evap*(T0/T_evap - 1) (None si T0 <= T_evap) ;
exergie électrique = puissance électrique ; exergie de chaleur =
Q_gen*(1 - T0/T_heat) bornée à 0 (+ avertissement si T_heat <= T0),
T_heat = paramètre explicite ou T_gen_K du résultat ;
rendement exergétique = exergie_froid/(électrique + chaleur) ;
énergie primaire = P_el*pe_el + Q_gen*pe_heat, COP primaire =
Q_evap/énergie_primaire (None si dénominateur nul) ;
rapport de Carnot (base électrique seulement) =
COP / (T_evap/(T_cond - T_evap)) ;
roues : somme sur les étages de ceil(w_k/(psi*u_tip^2)) et somme
continue somme_k w_k/(psi*u_tip^2), w_k = travail massique réel
de l'étage k (J/kg) ; Mach de pointe = u_tip/a(entrée du premier
compresseur) ; aires éjecteur par kW = diagnostics / (Q_evap en kW).
```

**Hypothèses**

Chaleur supposée fournie de façon isotherme à T_heat (optimiste :
le préchauffage du liquide se fait sous T_gen — voir le module) ;
paramètres ILLUSTRATIVE (choix de l'appelant, pas des valeurs de
littérature) : T0_K, les facteurs d'énergie primaire,
tip_speed_m_per_s et work_coefficient ;
travaux par étage dérivés des points d'état et des rôles
(stage_map) ; vitesse du son du backend (gaz seulement).

**Limites**

Le rendement exergétique suppose la chaleur isotherme ci-dessus ;
le COP primaire à pe_heat = 0 ne reflète que la pompe (avertissement) ;
le comptage de roues est un modèle simple en psi et u_tip imposés.

**Statuts**

Aucune exception pour la physique : un Result non-ok donne toutes les
valeurs à None avec la raison du cycle ; chaque critère non
applicable est None avec sa raison (jamais de nombre inventé).
Le résultat d'entrée n'est jamais muté.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
