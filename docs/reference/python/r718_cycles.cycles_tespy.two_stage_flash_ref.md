# r718_cycles.cycles_tespy.two_stage_flash_ref

Module : `backend/r718_cycles/cycles_tespy/two_stage_flash_ref.py`

<!-- GENERATED:begin -->
## `class TespyTwoStageFlashResult`

Résultat du réseau TESPy à bouteille : nombres seulement si ok.

## `def run_two_stage_flash_tespy(conditions: Conditions, params: Mapping[str, float]) -> TespyTwoStageFlashResult`

Résout le deux-étages à bouteille flash ouverte avec un réseau TESPy.

Construire le Network TESPy du cycle à bouteille (évaporateur,
compresseur 1, mélangeur et séparateur d'équilibre formant la
bouteille à la pression intermédiaire, compresseur 2,
condenseur, deux valves de détente, fermé par un
CycleCloser), imposer les spécifications (vapeur saturée en
sortie d'évaporateur, pression intermédiaire P_int en sortie
du compresseur 1 — les égalités de pression du mélangeur et
du séparateur la propagent à toute la bouteille — liquide
saturé en sortie de condenseur, débit de référence sur la
boucle basse, rendement isentropique des deux compresseurs),
résoudre par le solveur TESPy sans aucun calcul de cycle
maison, gardes post-résolution (aspirations vapeur et phases
des sorties de bouteille), puis mettre débits et puissances à
l'échelle linéaire de la capacité demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : eta_is (1, requis, dans (0, 1], sans défaut),
P_int_Pa (Pa, requis, fini strictement positif).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyTwoStageFlashResult | SI | COP électrique, puissance totale des compresseurs (W), chaleur rejetée au condenseur (W, positive), débit de la boucle basse m1 (kg/s), débit de la boucle haute m3 (kg/s), fraction vapeur de la bouteille (1, débit haute boucle sur la somme des débits de bouteille, issue des bilans du réseau et non imposée), huit points d'état. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP et la fraction sont intensifs. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie du
mélangeur (adiabatique), du séparateur d'équilibre (sorties
saturées liquide/vapeur à la pression d'entrée), des autres
composants ; valves isenthalpiques, compresseurs à eta_s
constant, échangeurs à pr=1, propriétés du fluide par TESPy
(CoolProp en interne). COP = Q_evaporateur / (P_comp1 +
P_comp2) (grandeurs TESPy).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pression
intermédiaire imposée à P_int (aucune perte dans la bouteille,
égalités de pression des composants de nœud) ; bouteille =
mélange adiabatique suivi d'une séparation d'équilibre
complète (même hypothèse que le cycle maison) ; réseau TESPy
en unités SI ; énergies cinétique/potentielle négligées ;
résolution au débit de référence de 1 kg/s sur la boucle
basse puis échelle linéaire (le réseau partage le pas de
différences finies commun du paquet, imposé sur toutes les
connexions avant la première résolution).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/two_stage_flash_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que
``simple_stage_ref``). Les bornes fines de faisabilité
(P_int entre les saturations, bilans de bouteille) relèvent
de l'enveloppe, qui applique la même politique que la maison.

**Statuts**

infeasible si un paramètre requis manque, si eta_is est hors
(0, 1], si P_int_Pa est non fini ou non positif, si
Q_evap <= 0 ou si T_cond <= T_evap ; out_of_domain si T_evap
est sous le point triple ; not_converged si le solveur TESPy
échoue ou ne converge pas, ou si une aspiration de compresseur
n'est pas de la vapeur ou une sortie de bouteille n'est pas
dans sa phase attendue après résolution (gardes communes du
module ``intercooler_common`` ; raison explicite, aucun
nombre). Les types faux des paramètres lèvent TypeError.

**Références**

``cycles/two_stage_flash.py`` (même physique, référence de
parité) ; ``cycles_tespy/simple_stage_ref.py`` (protocole de
résolution commun) ; ``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
