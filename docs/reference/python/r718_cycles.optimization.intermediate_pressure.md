# r718_cycles.optimization.intermediate_pressure

Module : `backend/r718_cycles/optimization/intermediate_pressure.py`

<!-- GENERATED:begin -->
## `class IntermediatePressureOptimum`

Résultat de l'optimisation de la pression intermédiaire.

À utiliser pour récupérer l'optimum calculé (P_int, COP, gain
sur la moyenne géométrique) et le Result complet correspondant.
Les champs numériques sont None sauf si le statut est ok, hormis
le COP de référence quand il est disponible.

**Entrées (unités)**

```text
``topology_id``/``status``/``reason`` ; optimum ``P_int_optimum_Pa``
(Pa), ``cop_optimum``/``cop_geometric_mean`` (1),
``relative_gain_vs_geometric_mean`` (1) ; ``n_evaluations`` (1),
``converged`` (bool), ``result`` (Result complet à l'optimum) ;
bornes ``P_evap_Pa``/``P_cond_Pa`` (Pa) ;
``at_feasibility_boundary`` (bool, cas intercooler).
```

**Sorties (unités)**

```text
Même objet immuable ; champs numériques None sauf si ``status`` vaut ok
(le COP à la moyenne géométrique peut exister même sans optimum).
```

**Équations**

```text
Définis par ``optimize_P_int`` (objectif, grille et candidats ci-dessous).
```

**Hypothèses**

``at_feasibility_boundary`` n'est vrai que si le candidat retenu est le
point de frontière Tsat(P_int) = T_int_out_K du cycle intercooler.

**Limites**

Ne porte ni la courbe complète ni les autres paramètres (dans ``result``).

**Statuts**

``ok`` avec candidat valide ; ``infeasible`` si moins de 3 points de
grille sont ok ; ``out_of_domain`` sous le point triple ;
``converged`` reflète le succès de SciPy sur le point retenu.

**Références**

TODO: à compléter après vérification des sources.

## `def optimize_P_int(cycle_id: str, conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> IntermediatePressureOptimum`

Maximise le COP sur P_int_Pa pour un cycle à deux étages.

À utiliser pour dimensionner la pression intermédiaire d'un
cycle à deux étages quand le choix de P_int est la question :
l'objectif est le COP électrique, les autres paramètres sont
figés. Le résultat distingue l'optimum affiné, la frontière de
faisabilité éventuelle et le meilleur point de grille.

**Entrées (unités)**

```text
``cycle_id`` (two_stage_flash_tank ou two_stage_intercooler) ;
``conditions`` (K, W) ; ``params`` (mapping : eta_is requis, et
pour l'intercooler T_int_out_K/T_sink_K fixés par l'appelant ;
toute clé P_int_Pa est remplacée par la recherche) ; ``backend``
optionnel.
```

**Sorties (unités)**

```text
``IntermediatePressureOptimum`` : optimum P_int_Pa (Pa), COP à
l'optimum et à la moyenne géométrique (1), gain relatif (1),
nombre d'évaluations (1), drapeau de convergence, Result complet.
```

**Équations**

```text
Objectif : maximiser COP(ln P_int) par minimize_scalar « bounded »
sur le bracket des voisins du meilleur point de grille (tolérance
xatol 1e-10 en ln(P)) ; grille de 25 points en ln(P) entre P_evap
et P_cond (point 13 = moyenne géométrique) ; candidats comparés :
point affiné SciPy, frontière de faisabilité intercooler
Psat(T_int_out_K) si dans les bornes, meilleur point de grille.
Points non-ok exclus comme candidats (valeur interne +infini,
jamais un COP rapporté) ; aucun titre de séparateur n'intervient ici.
```

**Hypothèses**

Recherche déterministe (aucun aléatoire) ; les autres paramètres sont
figés pendant l'optimisation ; le COP à la moyenne géométrique
vient du point 13 de la grille (None s'il est infaisable).
Garantie : l'optimum retenu ne peut pas être inférieur au meilleur
point de grille ni à la moyenne géométrique quand elle est faisable
(les candidats sont comparés avant la sélection).

**Limites**

Affinage seulement autour du meilleur point de grille : un objectif
multimodal pourrait donc faire manquer un optimum situé ailleurs.
Seuls les deux cycles à deux étages sont optimisés ; objectif = COP
électrique (pas l'exergie) ; tous les autres paramètres sont figés.

**Statuts**

Ne lève jamais pour la physique : ``infeasible`` si < 3 points de
grille ok (raison avec les comptages par statut) ;
``out_of_domain`` sous le point triple ou hors domaine backend.
``ValueError`` pour un cycle_id non supporté, ``TypeError`` pour
des paramètres faux typés (erreurs de programmation).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
