# r718_cycles.cycles.ejector_boost

Module : `backend/r718_cycles/cycles/ejector_boost.py`

<!-- GENERATED:begin -->
## `def run_ejector_boost(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle hybride éjecteur-boost.

À utiliser pour évaluer le surpresseur hybride chaleur+travail :
l'éjecteur thermique élève la vapeur aspirée jusqu'à P_mid, puis
un compresseur unique achève la compression. Le COP affiché ne
compte que l'électricité ; la chaleur du générateur est
rapportée séparément (COP thermique, chaleur par kW froid).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is``, ``eta_nozzle``,
``eta_mix``, ``eta_diffuser``, ``eta_pump``, ``T_gen_K`` (K),
``P_mid_Pa`` (Pa) — tous requis, sans défaut — et
``motive_superheat_K`` (K, optionnel, défaut 0) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1, ``cop_basis="hybrid"``),
``electric_power_W`` = W_comp + W_pump (W), ``thermal_input_W`` = Q_gen
(W) ; en ``diagnostics`` : w, COP thermique, chaleur/kW froid,
surchauffe d'entrée compresseur (K), puissances séparées (W),
vitesses/sections éjecteur.
```

**Équations**

```text
Composant éjecteur (E1)-(E12), sections (E13)-(E16), fermeture (E18)
de docs/ejector_model.md ; bilan
``Q_cond = Q_evap + Q_gen + W_comp + W_pump``.
```

**Hypothèses**

Celles du module ; l'état 5 est traité comme l'aspiration à l'arrêt
du compresseur (modèle eta_is existant).

**Limites**

Le COP affiché exclut la chaleur (voir les avertissements) ; HEM et
absence de blocage hérités du composant ; entrée compresseur humide
exclue du domaine modélisé.

**Statuts**

``infeasible`` si un paramètre requis manque/hors bornes, si ``P_mid``
n'est pas strictement entre P_evap et P_cond, si ``P_gen <= P_mid``,
sans racine, si toutes les racines sont humides (« wet compression
not modeled ») ou si Q_gen/W ne sont pas positifs ;
``out_of_domain`` si T_evap ou T_gen est sous le point triple ou hors
domaine backend ; ``TypeError`` si un type est faux.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
