# r718_cycles.cycles.n_stage_intercooler_tespy

Module : `backend/r718_cycles/cycles/n_stage_intercooler_tespy.py`

<!-- GENERATED:begin -->
## `def run_n_stage_intercooler_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``n_stage_intercooler`` avec le réseau TESPy.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de
l'API HTTP pour ``n_stage_intercooler`` : valide les
paramètres avec la même politique que le cycle maison
(pressions intermédiaires géométriques par défaut ou jeu
complet imposé, bornes de saturation et de refroidissement
nul par étage incluses), résout le réseau TESPy
(``cycles_tespy/n_stage_intercooler_ref.py``), puis convertit
son résultat en ``Result`` uniforme (points d'état 1..2N+2
contigus, mêmes rôles et libellés que le contrat historique).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
sans défaut), ``n_stages`` (entier >= 1, requis),
``T_int_out_K`` (K, requis, température commune à tous les
échangeurs, entre chaque ``Tsat(P_k)`` et chaque température
de refoulement ; ignorée si N = 1), ``P_int_1_Pa`` …
``P_int_{N-1}_Pa`` (Pa, optionnels en jeu complet, strictement
croissants entre les saturations), ``T_sink_K`` (K, optionnel,
puits externe), ``compressor_model`` (1, défaut 0).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance totale des
compresseurs (W), chaleur condenseur (W), duties
d'échangeur par étage et total (W ; total ``None`` et tuple
vide si N = 1), débit massique unique (kg/s, ``m1``..``mN``
égaux), débits volumiques aspirés par étage (m3/s), 2N+2
points d'état ; hors ``ok``, tous les champs numériques sont
``None`` et ``diagnostics`` est vide (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans par composant, compresseurs
à ``eta_s`` constant, échangeurs à ``pr`` = 1 avec sortie à
``T_int_out_K`` commune imposée et chaleur rejetée hors
boucle, détendeur isenthalpique, propriétés par TESPy
(CoolProp en interne) ; pressions ``P_k`` imposées en sortie
des compresseurs k < N ; résolution au débit de référence de
1 kg/s puis échelle linéaire des débits et puissances vers
``Q_evap_W`` ; ``Q_cond = Q_evap + W - somme(Q_int_k)``.
```

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression, température de sortie commune
imposée) ; les contrôles de bornes dépendant d'états
(températures de refoulement par étage pour les limites de
saturation et de refroidissement nul) sont répliqués à
l'identique de la maison avant la résolution réseau ;
conversion des états convergés par
``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
restaurés sur les rôles saturés (évaporateur, condenseur, et
toute sortie d'échangeur dans la bande de saturation de la
maison, hors refroidissement nul) ; le solveur maison demeure
l'implémentation de référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Bande de saturation : dans la tolérance maison autour de
chaque ``Tsat(P_k)``, la sortie d'échangeur correspondante est
imposée au réseau en vapeur saturée (x=1) plutôt qu'en
température — traitement commun du module
``cycles_tespy/intercooler_common.py`` (la spécification en
température y fait échouer le solveur TESPy, mesuré, et juste
sous Tsat décrirait un liquide aspiré là où la maison construit
une vapeur saturée) ; la garde d'aspiration du même module
rejette en outre toute solution convergée à aspiration non
vapeur, sans nombre ; aucun repli sur le solveur maison.

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable,
pressions intermédiaires ou ``T_int_out_K`` violant les gardes
d'étage de la maison), ``out_of_domain`` (sous le point triple
ou propriété hors domaine), ``not_converged`` (échec ou
non-convergence du solveur TESPy, ou aspiration non vapeur
après résolution ; raison rapportée sans nombre) ;
``TypeError`` pour un type de paramètre invalide (erreur de
programme).

**Références**

``cycles_tespy/n_stage_intercooler_ref.py`` (réseau) ;
``cycles/n_stage_intercooler.py`` (référence maison de
parité) ; ``cycles/two_stage_intercooler_tespy.py`` (enveloppe
du cas N = 2) ; ``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
