# r718_cycles.cycles.steam_jet_tespy

Module : `backend/r718_cycles/cycles/steam_jet_tespy.py`

<!-- GENERATED:begin -->
## `def run_steam_jet_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``steam_jet_single`` avec le réseau TESPy.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de
l'API HTTP pour ``steam_jet_single`` : valide les paramètres
avec la même politique que le cycle maison (rendements
éjecteur et pompe requis, surchauffe motrice optionnelle),
résout le réseau TESPy (``cycles_tespy/steam_jet_ref.py``),
puis convertit son résultat en ``Result`` uniforme (points
d'état 1..8 contigus, mêmes rôles et libellés que le contrat
historique). En cas d'échec du réseau, seule une preuve
explicite par évaluations directes du modèle d'éjecteur aux
bornes de recherche autorise le statut ``infeasible`` ;
sinon le statut ``not_converged`` est retourné tel quel.

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``T_gen_K`` (K, requis),
``eta_nozzle``, ``eta_mix``, ``eta_diffuser``, ``eta_pump``
(1, requis, sans défaut), ``motive_superheat_K`` (K,
optionnel, défaut 0), ``ejector_model`` (1, défaut 0 ; seul
le modèle HEM est enregistré côté maison).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP thermique (1), ``Q_gen`` (W), puissance
pompe (W), ``Q_cond`` (W), débits moteur/aspiré/condenseur
(kg/s), 8 points d'état ; diagnostics : taux d'entraînement,
vitesses de tuyère et de mélange, pression de décharge,
sections éjecteur. Les diagnostics de recherche de racine de
la maison (``w_solver_iterations``) n'ont pas d'équivalent
réseau et sont absents. Hors ``ok``, tous les champs
numériques sont ``None`` et ``diagnostics`` est vide
(règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans masse/énergie des échangeurs,
de l'éjecteur (résidu de pression du modèle HEM (E1)-(E12)),
pompe et détendeur isenthalpiques, propriétés par TESPy
(CoolProp en interne) ; fermeture ``P_out(w) = P_cond``
portée par le nœud de sortie éjecteur (condenseur à ``pr=1``) ;
résolution au débit de référence de 1 kg/s sur l'aspiration
puis échelle linéaire vers ``Q_evap_W``. Les points internes
2 et 4 sont ceux du point éjecteur réévalué à la solution
convergée ; les sections sont dimensionnées après résolution,
comme chez la maison.
```

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression hors éjecteur, pompe incompressible
à rendement constant côté TESPy) ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (générateur si
moteur saturé, évaporateur, condenseur) ; le solveur maison
demeure l'implémentation de référence de parité et n'intervient
jamais dans ce chemin.

**Limites**

Rendements constants sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Gardes post-résolution (spike) : aspiration ou moteur non
vapeur, ou modèle désavouant la solution convergée, rejettent
la solution en ``not_converged`` sans nombre ; aucun repli sur
le solveur maison.

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable,
``P_gen <= P_cond``, absence de racine prouvée par évaluations
directes du modèle aux bornes, effet frigorifique ou chaleur
générateur non positifs, dimensionnement en échec),
``out_of_domain`` (sous le point triple ou propriété hors
domaine), ``not_converged`` (échec ou non-convergence du
solveur TESPy sans preuve explicite d'infaisabilité, aspiration
hors garde ; raison rapportée sans nombre) ; ``TypeError``
pour un type de paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/steam_jet_ref.py`` (réseau) ;
``cycles/steam_jet.py`` (référence maison de parité) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
