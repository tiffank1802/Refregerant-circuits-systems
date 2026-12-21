# r718_cycles.cycles.open_ejector_evap_cond

Module : `backend/r718_cycles/cycles/open_ejector_evap_cond.py`

<!-- GENERATED:begin -->
## `def run_open_ejector_evap_cond(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ouvert avec éjecteurs côté évaporateur et condenseur (SERENADE, fig. 11).

À utiliser pour évaluer la configuration à deux éjecteurs (côté
évaporateur et côté condenseur) en cycle ouvert à contact direct.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : compresseur, éjecteur, et
paramètres de boucles ouvertes (``T_cold_return_K``, ``T_hot_return_K``,
``P_cold_loop_Pa``, ``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``).
```

**Sorties (unités)**

```text
``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
``COP cycle`` et puissances séparées dans ``diagnostics``, 18 points d'état.
```

**Équations**

```text
Éjecteur évaporateur (fermeture ``sep1``/``sep2``), éjecteur condenseur
résolu par bissection sur ``P_comp_out`` tel que ``P_out = P_cond``,
bilan global ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.
```

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; éjecteurs HEM ;
pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM non validé expérimentalement.

**Statuts**

``infeasible``, ``out_of_domain``, ``ok``.

**Références**

Rapport ADEME/APRED SERENADE (2019), figure 11 (p. 19).
<!-- GENERATED:end -->
