# r718_cycles.cycles.two_stage_flash

Module : `backend/r718_cycles/cycles/two_stage_flash.py`

<!-- GENERATED:begin -->
## `def run_two_stage_flash(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle deux-étages à ballon flash ouvert.

À utiliser pour comparer le désurchauffage par contact direct à
l'échangeur fermé : le premier compresseur refoule dans le
ballon, où le liquide détendu absorbe la surchauffe. La pression
intermédiaire est imposée par l'appelant ; le bilan du ballon
fixe le débit du second étage.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
``params`` : ``eta_is`` (1, (0, 1], requis) et ``P_int_Pa`` (Pa,
strictement entre P_evap et P_cond, requis) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissances (W), débits m1/m3
(kg/s, clés `evaporator`/`condenser`), rapports de pression par
étage (1), températures de refoulement (K), débits volumiques
aspirés par étage (m3/s), huit points d'état.
```

**Équations**

```text
Ballon : m3 = m1*(h2 - h5)/(h6 - h4) avec h4 = h3 (détente) ;
m1 = Q_evap/(h1 - h5) ; W et Q_cond comme en docstring de module.
Voir la docstring du module pour les équations complètes.
```

**Hypothèses**

Celles du module : même eta_is aux deux étages, séparation complète
au ballon, détentes isenthalpiques, sorties saturées.

**Limites**

Gain de l'expansion éjectée ici remplacée par un ballon : voir les
limites du module ; la pression intermédiaire est imposée, pas optimisée.

**Statuts**

``infeasible`` si un paramètre requis manque ou eta_is est hors
(0, 1], si Q_evap <= 0 ou T_cond <= T_evap, si P_int n'est pas
strictement entre les pressions de saturation, si un dénominateur
ou un débit calculé est <= 0, ou si W <= 0 ; ``out_of_domain`` si
T_evap est sous le point triple ou hors domaine backend ;
``TypeError`` si un type est faux.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
