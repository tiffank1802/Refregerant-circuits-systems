# r718_cycles.cycles_tespy.simple_stage_ref

Module : `backend/r718_cycles/cycles_tespy/simple_stage_ref.py`

<!-- GENERATED:begin -->
## `class TespyStatePoint`

Point d'état renvoyé par la résolution TESPy (SI, jamais inventé).

## `class TespyReferenceResult`

Résultat du spike TESPy : nombres seulement si status == "ok".

## `def run_simple_stage_tespy(conditions: Conditions, params: Mapping[str, float]) -> TespyReferenceResult`

Résout le cycle simple de référence avec un réseau TESPy.

Construire le Network TESPy du cycle à un étage, imposer les
spécifications (vapeur saturée en sortie d'évaporateur, liquide
saturé en sortie de condenseur, chaleur évaporée imposée,
rendement isentropique du compresseur) et résoudre par le
solveur TESPy, sans aucun calcul de cycle maison.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : eta_is (1, requis, dans (0, 1], sans défaut).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyReferenceResult | SI | COP électrique, puissance du compresseur (W), chaleur rejetée au condenseur (W, négative côté composant TESPy, rendue positive ici), débit massique (kg/s), quatre points d'état (K, Pa, J/kg, J/kg/K, titre). |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie de chaque
composant, valve isenthalpique, compresseur à eta_s constant,
propriétés du fluide par TESPy (CoolProp en interne).
COP = Q_evaporateur / P_compresseur (grandeurs TESPy).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; rapports de
pression des échangeurs pr=1 (aucune perte de pression) ;
réseau TESPy en unités SI ; énergies cinétique/potentielle
négligées (composants TESPy standards).

**Limites**

Spike P1 isolé : non enregistré dans TOPOLOGIES, pas exposé
par l'API. Un seul étage, rendement constant, sans carte.

**Statuts**

infeasible si eta_is manque ou hors (0, 1], si Q_evap <= 0 ou
si T_cond <= T_evap ; out_of_domain si T_evap est sous le point
triple ; not_converged si le solveur TESPy échoue ou ne
converge pas (raison = message TESPy, aucun nombre).
Les types faux des paramètres lèvent TypeError.

**Références**

docs/RECOMMANDATION_TESPY.md, première phase (critère COP 7,38 à
10/35 °C, eta_is 0,75) ; cycles/simple_stage.py (même physique).
<!-- GENERATED:end -->
