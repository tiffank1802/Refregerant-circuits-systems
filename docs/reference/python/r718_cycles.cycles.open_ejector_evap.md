# r718_cycles.cycles.open_ejector_evap

Module : `backend/r718_cycles/cycles/open_ejector_evap.py`

<!-- GENERATED:begin -->
## `def run_open_ejector_evap(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ouvert R718 avec éjecteur côté évaporateur (SERENADE, fig. 10).

À utiliser pour évaluer l'apport d'un éjecteur diphasique côté
évaporateur (alimenté par la pompe de boucle froide) sur la
pré-compression de la vapeur avant le compresseur mono-étage, en
conservant la même base de calcul (COP cycle et COP machine) que
``open_base``.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
``params`` : paramètres compresseur (``eta_is``), éjecteur
(``eta_nozzle``, ``eta_mix``, ``eta_diffuser``), boucles ouvertes
(``T_cold_return_K``, ``T_hot_return_K``, ``P_cold_loop_Pa``,
``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``), et sélecteurs
optionnels ``compressor_model`` / ``ejector_model`` ; ``backend``.
```

**Sorties (unités)**

```text
``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
``electric_power_W`` = W_comp + W_pump_cold + W_pump_hot (W),
``condenser_duty_W`` (W), ``mass_flow_kg_per_s`` = débit vapeur comprimé
(kg/s), ``mass_flows_kg_per_s``, ``diagnostics`` (``cop_cycle``,
``cop_machine``, puissances, ``w_entrainment_ratio``, ``pressure_lift_Pa``,
aires éjecteur), et 16 points d'état contigus.
```

**Équations**

```text
Pompes incompressibles ; éjecteur 1D HEM (E1)-(E16) ; fermeture
énergétique ``sep1``/``sep2`` ``m_v_sep(w) = (Q_evap + W_pump_cold)/(h9-h12)`` ;
bilan global ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.
```

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; séparation
complète ; éjecteur HEM (avertissement flashing) ; tout le débit de
boucle froide alimente la tuyère motrice ; pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM sans hors-équilibre de détente flash ni vanne
de by-pass partiel ; non validé contre des mesures expérimentales.

**Statuts**

``infeasible`` si un paramètre manque/est hors bornes, si les pressions
ou températures de boucle sont incohérentes, si aucune racine de
fermeture n'existe ou si le dimensionnement éjecteur échoue ;
``out_of_domain`` sous le point triple ou hors domaine backend ;
``TypeError`` si un type est faux.

**Références**

Rapport ADEME/APRED SERENADE (2019), figure 10 (p. 19) et section
2.2.2.2.2 (p. 20) (# TODO: verify source sur rendements et pertes de charge).
<!-- GENERATED:end -->
