# r718_cycles.cycles.open_base

Module : `backend/r718_cycles/cycles/open_base.py`

<!-- GENERATED:begin -->
## `def run_open_base(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle ouvert R718 à contact direct (SERENADE, figure 7).

À utiliser pour évaluer et comparer un cycle ouvert à contact direct
(où l'eau des boucles froide et chaude est directement le réfrigérant)
aux cycles fermés. Calcule simultanément le COP cycle (compresseur seul)
et le COP machine (compresseur + deux pompes de boucle) avec bilan
d'énergie fermé incluant l'échauffement hydraulique des pompes.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
``params`` : ``eta_is`` (1), ``T_cold_return_K`` (K), ``T_hot_return_K`` (K),
``P_cold_loop_Pa`` (Pa), ``P_hot_loop_Pa`` (Pa), ``eta_pump_cold`` (1),
``eta_pump_hot`` (1), et ``compressor_model`` optionnel (défaut 0) ;
``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
``electric_power_W`` = W_comp + W_pump_cold + W_pump_hot (W),
``condenser_duty_W`` (W), ``mass_flow_kg_per_s`` = débit vapeur (kg/s),
``mass_flows_kg_per_s`` (``vapor``, ``cold_loop``, ``hot_loop``, ``makeup``),
``diagnostics`` (``cop_cycle``, ``cop_machine``, puissances séparées),
et 11 points d'état contigus.
```

**Équations**

```text
Pompes incompressibles ; détentes isenthalpiques ; bilans de masse et
d'énergie sur les deux enceintes à contact direct ; fermeture exacte
``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot`` (voir module).
```

**Hypothèses**

Sorties vapeur et liquide saturées dans les deux enceintes ; aucune
perte de charge interne ; retour condensat vers l'évaporateur par
détendeur isenthalpique ; travail des pompes dissipé en enthalpie.

**Limites**

Modèle stationnaire sans pertes thermiques d'enceinte ni gaz
incondensables ; non validé contre des mesures expérimentales.

**Statuts**

``infeasible`` si un paramètre manque/est hors bornes, si
``T_cold_return_K <= T_evap_K``, ``T_hot_return_K >= T_cond_K``,
``P_cold_loop_Pa <= P_evap`` ou ``P_hot_loop_Pa <= P_cond``, ou si un
écart enthalpique ou débit est <= 0 ; ``out_of_domain`` sous le point
triple ou hors domaine backend ; ``TypeError`` si un type est faux.

**Références**

Rapport ADEME/APRED SERENADE (2019), figure 7 (cibles OCR indicatives ;
# TODO: verify source sur les paramètres de pompes et rendements).
<!-- GENERATED:end -->
