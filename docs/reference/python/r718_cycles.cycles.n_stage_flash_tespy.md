# r718_cycles.cycles.n_stage_flash_tespy

Module : `backend/r718_cycles/cycles/n_stage_flash_tespy.py`

<!-- GENERATED:begin -->
## `def run_n_stage_flash_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``n_stage_flash_cascade`` avec le réseau TESPy.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de
l'API HTTP pour ``n_stage_flash_cascade`` : valide les
paramètres avec la même politique que le cycle maison
(pressions intermédiaires géométriques par défaut ou jeu
complet imposé, bilans de bouteille vérifiés étage par
étage), résout le réseau TESPy
(``cycles_tespy/n_stage_flash_ref.py``), puis convertit son
résultat en ``Result`` uniforme (points d'état 1..4N
contigus, mêmes rôles et libellés que le contrat historique).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
sans défaut), ``n_stages`` (entier >= 1, requis),
``P_int_1_Pa`` … ``P_int_{N-1}_Pa`` (Pa, optionnels en jeu
complet, strictement croissants entre les saturations),
``compressor_model`` (1, défaut 0).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance totale des
compresseurs (W), chaleur condenseur (W), débits de boucle
``m1``..``mN`` (kg/s), débits volumiques aspirés par étage
(m3/s), 4N points d'état ; hors ``ok``, tous les champs
numériques sont ``None`` et ``diagnostics`` est vide
(règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans masse/énergie des mélangeurs
et séparateurs d'équilibre des bouteilles, compresseurs à
``eta_s`` constant, valves isenthalpiques, propriétés par
TESPy (CoolProp en interne) ; pressions ``P_k`` imposées en
sortie des compresseurs k < N et propagées à chaque
bouteille par les égalités de pression des nœuds ; résolution
au débit de référence de 1 kg/s sur la boucle basse m1 puis
échelle linéaire des débits et puissances vers ``Q_evap_W`` ;
``Q_cond = Q_evap + W`` (bilan télescopique). Les fractions
vapeur des bouteilles ne sont imposées nulle part : ce sont
les rapports des débits résolus des boucles.
```

**Hypothèses**

Celles du cycle maison (bouteilles = mélange direct
adiabatique puis séparation complète, sorties saturées,
aucune perte de pression, détentes isenthalpiques) ;
conversion des états convergés par
``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
restaurés sur les rôles saturés (évaporateur, condenseur,
sorties de bouteille) ; le solveur maison demeure
l'implémentation de référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Gardes post-résolution (module commun
``cycles_tespy/intercooler_common.py``) : toute aspiration de
compresseur non vapeur ou sortie de bouteille hors de sa
phase attendue rejette la solution en ``not_converged`` sans
nombre ; aucun repli sur le solveur maison.

**Statuts**

``ok``, ``infeasible`` (paramètre ou condition infaisable,
pressions intermédiaires invalides, effet frigorifique,
dénominateur ou débit de bouteille non positifs, puissance
non positive), ``out_of_domain`` (sous le point triple ou
propriété hors domaine), ``not_converged`` (échec ou
non-convergence du solveur TESPy, aspiration ou phase hors
garde ; raison rapportée sans nombre) ; ``TypeError`` pour un
type de paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/n_stage_flash_ref.py`` (réseau) ;
``cycles/n_stage_flash.py`` (référence maison de parité) ;
``cycles/two_stage_flash_tespy.py`` (enveloppe du cas N = 2) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
