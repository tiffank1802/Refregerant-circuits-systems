# r718_cycles.cycles.steam_jet

Module : `backend/r718_cycles/cycles/steam_jet.py`

<!-- GENERATED:begin -->
## `def run_steam_jet(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle à jet de vapeur mono-éjecteur.

À utiliser pour évaluer le cycle thermique mono-éjecteur à un
point de conception : le générateur impose la vapeur motrice,
l'éjecteur élève la vapeur aspirée jusqu'à la pression du
condenseur, et la pompe recycle le condensat moteur. La fonction
résout d'abord le taux d'entraînement, puis en déduit les débits
et les duties des trois échangeurs.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
``params`` : ``T_gen_K`` (K), ``eta_nozzle``, ``eta_mix``,
``eta_diffuser``, ``eta_pump`` (1, requis, sans défaut),
``motive_superheat_K`` (K, optionnel, défaut 0) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP thermique (1), ``thermal_input_power_W`` (W),
puissance pompe électrique (W), débits (kg/s), sections et vitesses
éjecteur en ``diagnostics`` (m², m/s, 1).
```

**Équations**

```text
Composant éjecteur (E1)-(E12), sections (E13)-(E16) et fermeture
(E17) de docs/ejector_model.md ; bilan
``Q_evap + Q_gen + W_pompe = Q_cond``.
```

**Hypothèses**

Celles du module (HEM, mélange à pression constante, aspiration au
repos) ; géométrie issue du point calculé, jamais en entrée.

**Limites**

Voir le module : HEM à ~1000 m/s, pas de blocage sonique du débit aspiré
aspiré, rendement constants, point de conception unique.

**Statuts**

``infeasible`` si un paramètre requis manque ou est hors bornes, si
``P_gen <= P_cond``, si Q_evap/Q_gen ne sont pas positifs, ou sans
racine dans (1e-4, 10] (raison NO_ROOT_REASON) ; ``out_of_domain`` si
T_evap ou T_gen est sous le point triple ou hors domaine backend.
Les types faux lèvent ``TypeError``.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
