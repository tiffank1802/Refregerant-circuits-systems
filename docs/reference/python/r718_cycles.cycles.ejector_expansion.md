# r718_cycles.cycles.ejector_expansion

Module : `backend/r718_cycles/cycles/ejector_expansion.py`

<!-- GENERATED:begin -->
## `def run_ejector_expansion(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle d'expansion à éjecteur.

À utiliser pour évaluer le cycle où l'éjecteur remplace le
détendeur : le liquide condensé se détend dans la tuyère,
entraîne la vapeur d'évaporateur, puis le séparateur alimente le
compresseur et l'évaporateur. La fermeture (E19) détermine w ;
le COP reste électrique (compresseur seul).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is``, ``eta_nozzle``,
``eta_mix``, ``eta_diffuser`` (1, requis, sans défaut) ; ``backend``
optionnel. Aucun paramètre de température de génération ni de pompe.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance compresseur (W),
``Q_cond`` (W), débits (kg/s) ; dans ``diagnostics`` : w (1), P_d (Pa),
lift (Pa), x_sep (1), nombre de racines (1), vitesses/sections éjecteur.
```

**Équations**

```text
Composant éjecteur (E1)-(E12), sections (E13)-(E16), fermeture (E19)
de docs/ejector_model.md ; bilan ``Q_cond = Q_evap + W`` et identité
``w = (hg(P_d) - h_3) / (h_1 - hf(P_d))``.
```

**Hypothèses**

Celles du module : séparation complète, HEM sur un liquide saturé qui
se détend (flashing), mélange à pression constante.

**Limites**

Voir le module et docs/ejector_model.md §9 : HEM de flashing,
col indicatif pour un liquide, pas de blocage du débit aspiré.

**Statuts**

``infeasible`` si un paramètre requis manque/hors bornes, si Q_evap
ou W n'est pas positif, si le dimensionnement échoue, ou sans racine
faisable (la raison donne les points valides et le nombre de racines) ;
``out_of_domain`` si T_evap est sous le point triple ou hors domaine
backend ; ``TypeError`` si un type est faux (programmation).

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
