# r718_cycles.cycles.c1_return_pump_tespy

Module : `backend/r718_cycles/cycles/c1_return_pump_tespy.py`

<!-- GENERATED:begin -->
## `def c1_return_pump_tespy_parameters() -> tuple[ParameterSpec, ...]`

Déclare les paramètres éditables du cycle C1 TESPy V2 et de ses modèles d'éjecteur.

À utiliser lors de l'enregistrement du cycle C1 TESPy V2 dans
``TOPOLOGIES`` pour décrire le sélecteur d'éjecteur TESPy, les
rendements associés et les paramètres des compresseurs et pompes,
sans inventer de valeur de littérature (règle n°3 et n°12).

**Entrées (unités)**

```text
Aucune.
```

**Sorties (unités)**

```text
Tuple de ``ParameterSpec`` (unités SI ou sans dimension, bornes,
dépendances ``depends_on``/``active_values`` et choix d'éjecteur).
```

**Équations**

```text
Aucune : métadonnées déclaratives du contrat.
```

**Hypothèses**

Convention unifiée à tous les cycles : ``ejector_model = 0`` active
``hem_constant_pressure`` et ``ejector_model = 1`` active ``elbel_0d``
(``Elbel0DEjector``). Le défaut unifié (index 0) est identique partout.

**Limites**

Les valeurs par défaut numériques sont ``None`` (requises par l'appelant).

**Statuts**

Aucun : construction déterministe.

**Références**

``cycles_tespy/c1_return_pump.py`` ; ``components/ejector_tespy/registry.py``.

## `def run_c1_return_pump_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute le cycle C1 TESPy V2 avec choix du composant éjecteur TESPy.

Point d'entrée canonique pour le registre ``TOPOLOGIES`` et l'API
HTTP : valide les paramètres, appelle ``run_c1_return_pump_tespy``,
puis convertit le résultat en ``Result`` uniforme avec points d'état
contigus 1..12, débits nommés et diagnostics conformes au contrat.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is``, ``pump_pr``,
``pump_eta_s``, ``return_pump_eta_s``,
``discharge_to_evap_pressure_ratio``, ``ejector_model`` (0=HEM TESPy
``hem_constant_pressure``, défaut unifié ; 1=Elbel 0D ``elbel_0d``)
et les paramètres actifs du modèle d'éjecteur choisi.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance totale (W), chaleur
condenseur (W), débits (kg/s), 12 points d'état contigus, flux
nommés et diagnostics ; hors ``ok``, tous les champs numériques sont
``None`` et ``diagnostics`` est vide (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy V2 (``cycles_tespy/c1_return_pump.py``) ;
``W_total = W_comp + W_mp + W_rp``, ``Q_cond = Q_evap + W_total``.
```

**Hypothèses**

Celles du réseau TESPy V2 ; valeurs initiales TESPy simples ; le
test de seuils C1 non vérifié n'est pas utilisé comme critère.

**Limites**

Une non-convergence TESPy près des limites de domaine est rapportée
honnêtement en ``not_converged`` sans nombre inventé.

**Statuts**

``ok``, ``not_converged``, ``infeasible`` ou ``out_of_domain`` ;
``TypeError`` pour un type de paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/c1_return_pump.py`` ; ``components/ejector_tespy/elbel_0d.py``.
<!-- GENERATED:end -->
