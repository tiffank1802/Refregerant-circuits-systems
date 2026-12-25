# r718_cycles.cycles.two_stage_flash_tespy

Module : `backend/r718_cycles/cycles/two_stage_flash_tespy.py`

<!-- GENERATED:begin -->
## `def run_two_stage_flash_tespy_cycle(conditions: Conditions, params: Mapping[str, float]) -> Result`

Exécute ``two_stage_flash_tank`` avec le réseau TESPy.

Point d'entrée canonique du registre ``TOPOLOGIES`` et de
l'API HTTP pour ``two_stage_flash_tank`` : valide les
paramètres avec la même politique que le cycle maison
(pression intermédiaire imposée strictement entre les
saturations, bilans de bouteille vérifiés), résout le réseau
TESPy (``cycles_tespy/two_stage_flash_ref.py``), puis
convertit son résultat en ``Result`` uniforme (points
d'état 1..8 contigus, mêmes rôles et libellés que le contrat
historique, deux débits de boucle ``evaporator``/``condenser``).

**Entrées (unités)**

```text
``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
sans défaut), ``P_int_Pa`` (Pa, requis, strictement entre les
saturations), ``compressor_model`` (1, défaut 0).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP électrique (1), puissance totale des
compresseurs (W), chaleur condenseur (W), débits m1 (boucle
basse) et m3 (boucle haute) en kg/s, débits volumiques
aspirés par étage (m3/s), 8 points d'état ; hors ``ok``,
tous les champs numériques sont ``None`` et ``diagnostics``
est vide (règle n°5).
```

**Équations**

```text
Celles du réseau TESPy : bilans masse/énergie du mélangeur et
du séparateur d'équilibre de la bouteille, compresseurs à
``eta_s`` constant, valves isenthalpiques, propriétés par
TESPy (CoolProp en interne) ; ``P_int_Pa`` imposée en sortie
du compresseur 1 et propagée à la bouteille par les égalités
de pression des nœuds ; résolution au débit de référence de
1 kg/s sur la boucle basse puis échelle linéaire des débits
et puissances vers ``Q_evap_W`` ; ``Q_cond = Q_evap + W``.
La fraction vapeur de la bouteille n'est imposée nulle part :
elle est le rapport des débits résolus des deux boucles.
```

**Hypothèses**

Celles du cycle maison (bouteille = mélange direct adiabatique
puis séparation complète, sorties saturées, aucune perte de
pression, détentes isenthalpiques) ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (évaporateur,
condenseur, sorties de bouteille) ; le solveur maison demeure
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
``P_int_Pa`` hors intervalle, effet frigorifique, dénominateur
de bouteille, débit haute boucle ou puissance non positifs),
``out_of_domain`` (sous le point triple ou propriété hors
domaine), ``not_converged`` (échec ou non-convergence du
solveur TESPy, aspiration ou phase hors garde ; raison
rapportée sans nombre) ; ``TypeError`` pour un type de
paramètre invalide (erreur de programme).

**Références**

``cycles_tespy/two_stage_flash_ref.py`` (réseau) ;
``cycles/two_stage_flash.py`` (référence maison de parité) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
