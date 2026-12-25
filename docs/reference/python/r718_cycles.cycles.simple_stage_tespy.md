# r718_cycles.cycles.simple_stage_tespy

Module : `backend/r718_cycles/cycles/simple_stage_tespy.py`

<!-- GENERATED:begin -->
## `def run_simple_stage_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``simple_stage`` avec le réseau TESPy de référence.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de l'API
HTTP pour ``simple_stage`` : valide les paramètres avec la même
politique que le cycle maison, résout le réseau TESPy
(``cycles_tespy/simple_stage_ref.py``), puis convertit son
résultat en ``Result`` uniforme (points d'état 1..4 contigus,
mêmes rôles et libellés que le contrat historique).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
sans défaut), ``compressor_model`` (1, défaut 0 = rendement
isentropique constant).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance compresseur (W),
chaleur condenseur (W), débit massique (kg/s), débit volumique
aspiré (m3/s), rapport de pression (1), température de
refoulement (K), 4 points d'état ; hors ``ok``, tous les champs
numériques sont ``None`` et ``diagnostics`` est vide (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans par composant, détendeur
isenthalpique, compresseur à ``eta_s`` constant, propriétés par
TESPy (CoolProp en interne) ; résolution au débit de référence
de 1 kg/s puis échelle linéaire des débits et puissances vers
``Q_evap_W`` (réseau sans géométrie dimensionnée, équations
intensives) ; ``Q_cond = Q_evap + W``.
```

**Hypothèses**

Sorties évaporateur/condenseur saturées (titres restaurés sur les
rôles évap_outlet/cond_outlet, la paire (P,H) étant ambiguë au
bord de saturation), aucune perte de pression
(``pr`` = 1 sur les échangeurs) ; conversion des états convergés
par ``DEFAULT_BACKEND.state("P", p, "H", h)`` afin de restaurer la
sémantique du contrat pour le titre (``None`` hors saturation, par
exemple au refoulement surchauffé) et pour la densité ; le
solveur maison demeure l'implémentation de référence de parité.

**Limites**

Un seul étage, rendement constant sans carte ; l'échelle linéaire
cesse d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle maison
n'est pas applicable (TESPy impose son fluide eau).

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable),
``out_of_domain`` (sous le point triple ou propriété hors domaine),
``not_converged`` (échec ou non-convergence du solveur TESPy,
raison rapportée sans nombre) ; ``TypeError`` pour un type de
paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/simple_stage_ref.py`` (réseau) ;
``cycles/simple_stage.py`` (référence maison de parité) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
