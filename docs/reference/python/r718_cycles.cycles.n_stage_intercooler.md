# r718_cycles.cycles.n_stage_intercooler

Module : `backend/r718_cycles/cycles/n_stage_intercooler.py`

<!-- GENERATED:begin -->
## `def run_n_stage_intercooler(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute la cascade d'échangeurs intermédiaires à N étages.

À utiliser pour balayer N avec un refroidissement intermédiaire
fermé à température de sortie commune : chaque étage voit la
même consigne T_int_out_K et le débit est unique. C'est
l'analogue fermé de la cascade flash, directement comparable à N
égal.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1), ``n_stages``
(entier >= 1), ``T_int_out_K`` (K) requis ; ``T_sink_K`` (K)
optionnel ; clés ``P_int_k_Pa`` optionnelles (jeu complet) ;
``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), ``W`` et ``Q_cond`` (W),
duties d'échangeur par étage et total (W), débits ``m1``..``mN``
(kg/s, tous égaux), rapports/températures par étage, 2N+2 points.
```

**Équations**

```text
Pressions égales par défaut ou P_int_k_Pa fournis ; par étage k < N :
refroidissement à P_k jusqu'à T_int_out_K (garde Tsat/refoulement) ;
bilan Q_cond = Q_evap + W - somme(Q_int_k) (docstring du module).
```

**Hypothèses**

Celles du module ; à N = 1, T_int_out_K est ignoré (aucun échangeur,
aucun avertissement de puits, duty total None).

**Limites**

Même température de sortie pour tous les échangeurs ; puits externe
non modélisé ; pressions intermédiaires non optimisées.

**Statuts**

``infeasible`` si eta_is manque/hors (0, 1], si n_stages manque, n'est
pas entier ou < 1, si T_int_out_K manque, si Q_evap <= 0 ou
T_cond <= T_evap, si les clés P_int_* sont partielles/désordonnées/
hors bornes, si T_int_out_K viole une garde d'échangeur, ou si
l'effet frigorifique/W n'est pas positif ; ``out_of_domain`` si
T_evap est sous le point triple ou hors domaine ; ``TypeError`` si
un type est faux.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
