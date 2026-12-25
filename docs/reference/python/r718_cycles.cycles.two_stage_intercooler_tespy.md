# r718_cycles.cycles.two_stage_intercooler_tespy

Module : `backend/r718_cycles/cycles/two_stage_intercooler_tespy.py`

<!-- GENERATED:begin -->
## `def run_two_stage_intercooler_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``two_stage_intercooler`` avec le réseau TESPy.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de
l'API HTTP pour ``two_stage_intercooler`` : valide les
paramètres avec la même politique que le cycle maison
(pression intermédiaire et température de sortie
d'échangeur imposées, bornes de saturation et de
refroidissement nul incluses), résout le réseau TESPy
(``cycles_tespy/two_stage_intercooler_ref.py``), puis
convertit son résultat en ``Result`` uniforme (points
d'état 1..6 contigus, mêmes rôles et libellés que le
contrat historique).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
sans défaut), ``P_int_Pa`` (Pa, requis, strictement entre
les saturations), ``T_int_out_K`` (K, requis, entre
``Tsat(P_int)`` et la température de refoulement du
1er étage), ``T_sink_K`` (K, optionnel, puits externe),
``compressor_model`` (1, défaut 0).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance totale des
compresseurs (W), chaleur condenseur (W), duty
d'échangeur (W, total et par étage unique), débit massique
unique (kg/s), débits volumiques aspirés par étage (m3/s),
6 points d'état ; hors ``ok``, tous les champs numériques
sont ``None`` et ``diagnostics`` est vide (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans par composant, compresseurs
à ``eta_s`` constant, échangeur à ``pr`` = 1 avec sortie à
``T_int_out_K`` imposée et chaleur rejetée hors boucle,
détendeur isenthalpique, propriétés par TESPy (CoolProp en
interne) ; ``P_int_Pa`` imposée en sortie du compresseur 1 ;
résolution au débit de référence de 1 kg/s puis échelle
linéaire des débits et puissances vers ``Q_evap_W`` ;
``Q_cond = Q_evap + W - Q_int``.
```

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression, échangeur à température de sortie
imposée) ; les contrôles de bornes dépendant d'un état
(température de refoulement du 1er étage pour la limite de
refroidissement nul) sont répliqués à l'identique de la
maison avant la résolution réseau ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (évaporateur,
condenseur, et sortie d'échangeur dans la bande de saturation
de la maison) ; le solveur maison demeure l'implémentation de
référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Bande de saturation : dans la tolérance maison autour de
``Tsat(P_int_Pa)``, la sortie d'échangeur est imposée au
réseau en vapeur saturée (x=1) plutôt qu'en température —
la spécification en température y fait échouer le solveur
TESPy (mesuré, « bad input for other », TESPy 0.12.4) et,
juste sous Tsat, décrirait un liquide aspiré là où la
maison construit une vapeur saturée ; aucun repli sur le
solveur maison dans les deux formulations.

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable,
bornes ``P_int_Pa``/``T_int_out_K`` violées au-delà des
tolérances maison), ``out_of_domain`` (sous le point triple
ou propriété hors domaine), ``not_converged`` (échec ou
non-convergence du solveur TESPy, raison rapportée sans
nombre) ; ``TypeError`` pour un type de paramètre invalide
(erreur de programme).

**Références**

``cycles_tespy/two_stage_intercooler_ref.py`` (réseau) ;
``cycles/two_stage_intercooler.py`` (référence maison de
parité) ; ``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
