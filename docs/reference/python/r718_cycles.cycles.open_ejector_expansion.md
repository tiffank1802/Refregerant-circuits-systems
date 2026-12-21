# r718_cycles.cycles.open_ejector_expansion

Module : `backend/r718_cycles/cycles/open_ejector_expansion.py`

<!-- GENERATED:begin -->
## `def run_open_ejector_expansion(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ouvert avec éjecteur en lieu et place du détendeur (SERENADE, fig. 13).

À utiliser pour évaluer le remplacement du détendeur de retour condensat
par un éjecteur diphasique en cycle ouvert à contact direct.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : compresseur, éjecteur, boucles
ouvertes (``T_cold_return_K``, ``T_hot_return_K``, ``P_cold_loop_Pa``,
``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``).
```

**Sorties (unités)**

```text
``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
``COP cycle`` et puissances séparées dans ``diagnostics``, 15 points d'état.
```

**Équations**

```text
Fermeture séparateur ``x_sep(w) = 1 / (1 + w)`` ; bilan global
``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.
```

**Hypothèses**

Sorties saturées ; éjecteur HEM (avertissement flashing) ; pertes de charge nulles.

**Limites**

Modèle stationnaire HEM non validé expérimentalement.

**Statuts**

``infeasible``, ``out_of_domain``, ``ok``.

**Références**

Rapport ADEME/APRED SERENADE (2019), figure 13 (p. 19).
<!-- GENERATED:end -->
