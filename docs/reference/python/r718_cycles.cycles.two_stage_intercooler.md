# r718_cycles.cycles.two_stage_intercooler

Module : `backend/r718_cycles/cycles/two_stage_intercooler.py`

<!-- GENERATED:begin -->
## `def run_two_stage_intercooler(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle deux-étages à échangeur intermédiaire fermé.

À utiliser pour évaluer la variante à échangeur fermé du deux-
étages : le refroidissement intermédiaire est une température de
sortie imposée et la chaleur part hors de la boucle. Elle sert
de référence au refroidissement direct par ballon à pression
intermédiaire égale.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1), ``P_int_Pa`` (Pa),
``T_int_out_K`` (K) requis ; ``T_sink_K`` (K) optionnel ; ``backend``
optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissances (W), duty d'échangeur
(W, total et par étage unique), débits volumiques aspirés par
étage (m3/s), six points d'état.
```

**Équations**

```text
Échangeur : Q_int = m*(h2 - h3) à P_int constant ; m = Q_evap/(h1 - h6)
(h6 = h5 par le détendeur) ; bilan Q_cond = Q_evap + W - Q_int.
Voir la docstring du module.
```

**Hypothèses**

Celles du module ; à T_int_out_K = Tsat(P_int) l'aspiration du
compresseur 2 est une vapeur saturée (évaluée par (P, x=1)).

**Limites**

Le puits externe n'est pas modélisé (ni débit ni température variable) ;
l'échangeur est réduit à sa température de sortie imposée.

**Statuts**

``infeasible`` si un paramètre requis manque ou eta_is est hors
(0, 1], si Q_evap <= 0 ou T_cond <= T_evap, si P_int n'est pas
strictement entre les saturations, si T_int_out_K < Tsat(P_int)
(au-delà de la tolérance) ou > T2 (au-delà de la tolérance), si
l'effet frigorifique ou W n'est pas positif ; ``out_of_domain`` si
T_evap est sous le point triple ou hors domaine ; ``TypeError`` si
un type est faux.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
