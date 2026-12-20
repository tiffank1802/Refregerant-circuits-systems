# r718_cycles.sweeps.variants

Module : `backend/r718_cycles/sweeps/variants.py`

<!-- GENERATED:begin -->
## `class Variant`

Une variante nommée d'une topologie enregistrée.

À utiliser dans les balayages pour associer un nom stable, une
topologie et un constructeur de paramètres dépendant des
températures de grille. Les métadonnées (T_gen, exposant de
P_mid, N) sont recopiées dans chaque ligne du DataFrame.

**Entrées (unités)**

```text
``name``/``topology_id`` (str) ; ``params_builder`` (callable
(K, K) -> mapping) ; ``t_gen_K`` (K ou None), ``p_mid_exponent``
(1 ou None), ``n_stages`` (entier ou None).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune : le constructeur encapsule les formules (par exemple
P_mid = P_evap*(P_cond/P_evap)^exposant pour le boost).
```

**Hypothèses**

Les constructeurs sont purs et déterministes (pressions de saturation
lues via le backend pour les exposants de P_mid).

**Limites**

Les noms sont stables (ils apparaissent dans les cartes exportées) :
les changer est un changement de schéma pour les lecteurs des cartes.

**Statuts**

Aucun statut propre : la validation des paramètres est faite par
``validate_params`` côté API et par les cycles côté physique.

**Références**

TODO: à compléter après vérification des sources.

## `def default_variants(*, eta_is: float, eta_nozzle: float, eta_mix: float, eta_diffuser: float, eta_pump: float, intercooler_sink_K: float, intercooler_approach_K: float, t_gen_C: Sequence[float], boost_p_mid_exponents: Sequence[float] = (1.0 / 3.0, 0.5, 2.0 / 3.0), backend: PropertyBackend | None = None) -> list[Variant]`

Construit l'ensemble de variantes standard des balayages.

À utiliser pour construire l'ensemble standard en une seule
fois, avec les mêmes efficacités sur toutes les variantes. Les
températures de génération basses sont volontaires : leurs
points infaisables sont de l'information pour les applications à
chaleur basse température.

**Entrées (unités)**

```text
Tous requis, sans défaut : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
``eta_diffuser``, ``eta_pump`` (1) ; ``intercooler_sink_K`` (K) et
``intercooler_approach_K`` (K, écart) ; ``t_gen_C`` (liste, °C).
Optionnel : ``boost_p_mid_exponents`` (1, défaut (1/3, 1/2, 2/3)) et
``backend``. Les rendements sont des fixtures ILLUSTRATIVE.
```

**Sorties (unités)**

```text
Liste de ``Variant`` : simple_stage ; flash N=2..5 ; intercooler
N=2..4 (T_int_out_K = sink + approach) ; ejector_expansion ;
steam_jet par T_gen ; ejector_boost par T_gen x exposant.
```

**Équations**

```text
P_mid(Te, Tc) = Psat(Te) * (Psat(Tc)/Psat(Te))**exposant pour le boost ;
T_int_out = intercooler_sink_K + intercooler_approach_K (K, écart).
```

**Hypothèses**

Les températures de génération basses (liste en °C) sont volontaires :
les points infaisables qui en résultent sont de l'information.

**Limites**

Les noms de variantes font partie du schéma des cartes exportées.

**Statuts**

Aucun statut propre : les valeurs sont validées par les cycles.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
