# r718_cycles.cycles.open_ejector_evap_two_stage

Module : `backend/r718_cycles/cycles/open_ejector_evap_two_stage.py`

<!-- GENERATED:begin -->
## `def run_open_ejector_evap_two_stage(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ouvert avec éjecteur côté évaporateur et bi-étagé intercooler (SERENADE fig. 12).

À utiliser pour évaluer la configuration retenue dans le rapport
SERENADE (figure 12) : éjecteur diphasique côté évaporateur alimenté
par la pompe de boucle froide, suivi d'une compression bi-étagée avec
refroidisseur intermédiaire fermé avant le condenseur à contact direct.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
``params`` : compresseur (``eta_is``), éjecteur (``eta_nozzle``,
``eta_mix``, ``eta_diffuser``), étage intermédiaire (``P_int_Pa``,
``T_int_out_K``, ``T_sink_K`` optionnel), boucles ouvertes
(``T_cold_return_K``, ``T_hot_return_K``, ``P_cold_loop_Pa``,
``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``), et sélecteurs
optionnels ``compressor_model`` / ``ejector_model`` ; ``backend``.
```

**Sorties (unités)**

```text
``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
``electric_power_W`` = W_comp + W_pumps (W), ``condenser_duty_W`` (W),
``intercooler_duty_W`` (W), champs par étage (2 étages), ``diagnostics``
(``cop_cycle``, ``cop_machine``, puissances, éjecteur), et 18 points
d'état contigus.
```

**Équations**

```text
Pompes incompressibles ; éjecteur 1D HEM (E1)-(E16) ; fermeture
``sep1``/``sep2`` ; compression bi-étagée avec ``Q_int = m_v*(h10-h11)`` ;
bilan global ``Q_cond + Q_int = Q_evap + W_comp + W_pumps``.
```

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; éjecteur HEM
(avertissement flashing) ; échangeur intermédiaire isobare à P_int ;
pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM sans hors-équilibre flash ni vanne de by-pass ;
non validé contre des mesures expérimentales.

**Statuts**

``infeasible`` si un paramètre manque/est hors bornes, si ``P_int_Pa``
n'est pas dans ``(P_d, P_cond)``, si ``T_int_out_K`` est hors
``[Tsat(P_int), T10]``, ou sans racine de fermeture ; ``out_of_domain``
sous le point triple ou hors domaine backend ; ``TypeError`` si type faux.

**Références**

Rapport ADEME/APRED SERENADE (2019), figure 12 (p. 19) et p. 20
(# TODO: verify source sur rendements et pertes de charge).
<!-- GENERATED:end -->
