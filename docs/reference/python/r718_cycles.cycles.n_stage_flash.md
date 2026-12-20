# r718_cycles.cycles.n_stage_flash

Module : `backend/r718_cycles/cycles/n_stage_flash.py`

<!-- GENERATED:begin -->
## `def run_n_stage_flash(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute la cascade de ballons flash à N étages.

À utiliser pour balayer le nombre d'étages avec ballons flash en
cascade : chaque ballon alimente l'étage suivant en vapeur et
l'étage précédent en liquide détendu. Les pressions
intermédiaires sont égales par défaut, ou imposées par les clés
P_int_k_Pa.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
``n_stages`` (entier >= 1, requis, lu comme un nombre), et soit
aucune clé ``P_int_k_Pa``, soit toutes les clés P_int_1..P_int_{N-1}
(Pa) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), ``W`` et ``Q_cond`` (W), débits
``m1``..``mN`` (kg/s), rapports de pression et températures de
refoulement par étage, débits volumiques aspirés par étage
(m3/s), 4N points d'état.
```

**Équations**

```text
Pressions par défaut : P_k = P_evap*(P_cond/P_evap)^(k/N) ; sinon les
clés P_int_k_Pa fournies. Débits par la récurrence du ballon
(docstring du module) ; bilan télescopique Q_cond = Q_evap + W.
```

**Hypothèses**

Celles du module : même eta_is partout, séparation complète,
détentes isenthalpiques, sorties saturées.

**Limites**

Pour N = 1, aucun ballon : le cycle se réduit au cycle simple.
Les pressions intermédiaires ne sont pas optimisées ici (2c ne
concerne que le cas à deux étages).

**Statuts**

``infeasible`` si eta_is manque/hors (0, 1], si n_stages manque, n'est
pas entier ou < 1, si Q_evap <= 0 ou T_cond <= T_evap, si un jeu
partiel de clés P_int_* est fourni, si elles ne sont pas strictement
croissantes/entre les saturations, ou si un dénominateur/débit
calculé est <= 0 ; ``out_of_domain`` si T_evap est sous le point
triple ou hors domaine ; ``TypeError`` si un type est faux.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
