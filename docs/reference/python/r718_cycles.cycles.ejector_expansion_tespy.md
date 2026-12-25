# r718_cycles.cycles.ejector_expansion_tespy

Module : `backend/r718_cycles/cycles/ejector_expansion_tespy.py`

<!-- GENERATED:begin -->
## `def run_ejector_expansion_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``ejector_expansion`` avec le réseau TESPy C1 V1.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de l'API
HTTP pour ``ejector_expansion`` : valide les paramètres avec la
même politique que les branches maison (HEM par défaut, Elbel
si ``ejector_model = 1``), résout le réseau TESPy C1 V1 avec le
composant éjecteur sélectionné, puis convertit son résultat en
``Result`` uniforme (points d'état 1..9 contigus, mêmes rôles
et libellés que le contrat historique).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
``compressor_model`` (1, défaut 0) ; selon le modèle
sélectionné, ``eta_nozzle``/``eta_mix``/``eta_diffuser``
(1, requis) pour ``ejector_model = 0`` ou ``eta_elbel``
(1 dans [0, 1], requis) pour ``ejector_model = 1``.
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1, compresseur ; pompe
primaire quasi nulle à ``pr = 1 + 1e-6``, non rapportée),
puissance compresseur (W),
``Q_cond`` (W), débits motive/aspiré/condenseur (kg/s),
9 points d'état ; diagnostics : taux d'entraînement (1),
pression de décharge et élévation (Pa), qualité au séparateur
(1), vitesses et sections éjecteur (HEM). Hors ``ok``, tous
les champs numériques sont ``None`` (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy V1 : bilans par composant, équation du
composant éjecteur sélectionné (HEM (E1)-(E12) ou forme
produit d'Elbel 0D), flash d'équilibre du séparateur dont
l'identité (E19) ``x_sep = 1/(1+w)`` émerge des bilans, pompe
primaire à ``pr`` et ``eta_s`` fixtures, détendeur
isenthalpique, compresseur à ``eta_s`` ; résolution au débit
de référence de 1 kg/s puis échelle linéaire vers
``Q_evap_W`` ; garde de seconde loi
``(1+w)*s_out >= s_m + w*s_s`` à la solution convergée.
```

**Hypothèses**

Sorties évaporateur/condenseur saturées, séparation complète
au séparateur, aucune perte de pression (``pr`` = 1 sur les
pompe primaire en quasi-no-op numérique
(``pump_pr = 1 + 1e-6``, ``pump_eta_s = 0,7`` sans effet à
cette limite) alors que le cycle maison n'a pas de pompe —
l'écart induit est mesuré en parité (COP/w à ~1e-9 près) ; états
internes 4/5 issus du point éjecteur réévalué à la solution
(HEM) ou reconstruits aux références isentropique/mélangée
(Elbel) ; titres saturés restaurés sur les rôles saturés, la
paire (P,H) étant ambiguë au bord du dôme.

**Limites**

Un seul point de fonctionnement par résolution, sans carte ni
géométrie dimensionnée dans le réseau (les sections HEM sont
dimensionnées après résolution, comme chez la maison ; l'aire
de col reste sensible à l'état moteur à la saturation : écart
résiduel mesuré ~4e-4 relatif aux points fixtures, toutes les
autres aires à ~1e-8) ; pas
de balayage en w : lorsque la fermeture admet plusieurs
racines, le réseau retourne celle que son solveur atteint
depuis ses valeurs initiales génériques, sans sélection au
COP maximal ; les diagnostics de balayage maison (``n_roots``,
``w_solver_iterations``) n'ont pas d'équivalent réseau et sont
absents ; le backend de propriétés personnalisé des branches
maison n'est pas applicable (TESPy impose son fluide eau).

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable,
seconde loi violée à la solution), ``out_of_domain`` (sous le
point triple ou propriété hors domaine), ``not_converged``
(échec, non-convergence ou rejet du modèle à la solution,
raison rapportée sans nombre) ; ``TypeError`` pour un type de
paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/c1_precompression.py`` (réseau V1 et
constructeur public) ; ``cycles/ejector_expansion.py`` et
``cycles/_ejector_expansion_elbel.py`` (références maison de
parité) ; ``docs/ejector_model.md`` (E1)-(E19) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
