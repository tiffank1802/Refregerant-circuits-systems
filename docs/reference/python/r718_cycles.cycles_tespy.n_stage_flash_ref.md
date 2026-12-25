# r718_cycles.cycles_tespy.n_stage_flash_ref

Module : `backend/r718_cycles/cycles_tespy/n_stage_flash_ref.py`

<!-- GENERATED:begin -->
## `class TespyNStageFlashResult`

Résultat du réseau TESPy en cascade : nombres seulement si ok.

## `def run_n_stage_flash_tespy(conditions: Conditions, params: Mapping[str, float]) -> TespyNStageFlashResult`

Résout la cascade de bouteilles flash à N étages avec un réseau TESPy.

Construire le Network TESPy de la cascade (évaporateur,
N compresseurs entrecoupés de N−1 bouteilles — mélangeur
adiabatique et séparateur d'équilibre — condenseur, valves de
détente en cascade vers les bouteilles et l'évaporateur,
fermé par un CycleCloser), imposer les spécifications
(vapeur saturée en sortie d'évaporateur, pressions
intermédiaires P_k en sortie des compresseurs k < N —
propagées à chaque bouteille par les égalités de pression
des nœuds — liquide saturé en sortie de condenseur, débit de
référence 1 kg/s sur la boucle basse, rendement isentropique
commun), résoudre par le solveur TESPy sans aucun calcul de
cycle maison, gardes post-résolution (aspirations vapeur et
phases des sorties de chaque bouteille), puis mettre débits
et puissances à l'échelle linéaire de la capacité demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : eta_is (1, requis, dans (0, 1], sans défaut),
n_stages (entier >= 1, requis), P_int_1_Pa …
P_int_{N-1}_Pa (Pa, requis si N >= 2, interdits si N = 1,
finis strictement positifs et strictement croissants).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyNStageFlashResult | SI | COP électrique, puissance totale des compresseurs (W), chaleur rejetée au condenseur (W, positive), débits de boucle m1…mN (kg/s, tuple de N valeurs), fractions vapeur des bouteilles (1, tuple de N−1 valeurs issues des bilans du réseau et non imposées ; tuple vide si N = 1), 4N points d'état. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP et les fractions sont intensifs. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie des
mélangeurs (adiabatiques) et des séparateurs d'équilibre
(sorties saturées liquide/vapeur à la pression d'entrée), des
autres composants ; valves isenthalpiques, compresseurs à
eta_s constant, échangeurs à pr=1, propriétés du fluide par
TESPy (CoolProp en interne). COP = Q_evaporateur / somme des
puissances compresseur (grandeurs TESPy).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pressions
intermédiaires imposées (aucune perte dans les bouteilles,
égalités de pression des composants de nœud) ; bouteilles =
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
``cycles/n_stage_flash_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que les autres
constructions du paquet). Aucune borne haute sur N ici (la
maison n'en impose pas ; la couche API borne les ressources).
Les bornes fines de faisabilité (pressions strictement entre
les saturations, bilans de bouteilles, débits positifs)
relèvent de l'enveloppe, qui applique la même politique que
la maison.

**Statuts**

infeasible si un paramètre requis manque, si eta_is est hors
(0, 1], si n_stages n'est pas un entier >= 1, si les pressions
intermédiaires sont incomplètes, interdites (N = 1), non
finies, non positives ou non croissantes, si Q_evap <= 0 ou si
T_cond <= T_evap ; out_of_domain si T_evap est sous le point
triple ; not_converged si le solveur TESPy échoue ou ne
converge pas, ou si une aspiration de compresseur n'est pas
de la vapeur ou une sortie de bouteille n'est pas dans sa
phase attendue après résolution (gardes communes du module
``intercooler_common`` ; raison explicite, aucun nombre).
Les types faux des paramètres lèvent TypeError.

**Références**

``cycles/n_stage_flash.py`` (même physique, référence de
parité) ; ``cycles_tespy/two_stage_flash_ref.py`` (cas N = 2) ;
``cycles_tespy/simple_stage_ref.py`` (cas N = 1) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
