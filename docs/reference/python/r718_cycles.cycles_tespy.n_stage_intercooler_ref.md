# r718_cycles.cycles_tespy.n_stage_intercooler_ref

Module : `backend/r718_cycles/cycles_tespy/n_stage_intercooler_ref.py`

<!-- GENERATED:begin -->
## `class TespyNStageResult`

Résultat du réseau TESPy N-étages : nombres seulement si ok.

## `def run_n_stage_intercooler_tespy(conditions: Conditions, params: Mapping[str, float], *, saturation_tol_K: float | None = None) -> TespyNStageResult`

Résout la cascade N-étages à échangeurs fermés avec un réseau TESPy.

Construire le Network TESPy de la cascade (évaporateur,
N compresseurs entrecoupés de N−1 échangeurs fermés,
condenseur, valve, fermée par un CycleCloser), imposer les
spécifications (vapeur saturée en sortie d'évaporateur,
pressions intermédiaires P_k en sortie des compresseurs
k < N, température commune T_int_out en sortie de chaque
échangeur ou vapeur saturée dans la bande, liquide saturé en
sortie de condenseur, débit de référence en entrée de cycle,
rendement isentropique commun des compresseurs), résoudre
par le solveur TESPy sans aucun calcul de cycle maison, garde
d'aspiration vapeur post-résolution, puis mettre débits et
puissances à l'échelle linéaire de la capacité demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : eta_is (1, requis, dans (0, 1], sans défaut),
n_stages (entier >= 1, requis), T_int_out_K (K, requis, fini ;
ignoré si N = 1), P_int_1_Pa … P_int_{N-1}_Pa (Pa, requis si
N >= 2, interdits si N = 1, finis strictement positifs et
strictement croissants) ; ``saturation_tol_K`` (K, défaut
None) : demi-largeur de la bande de saturation autour de
chaque ``Tsat(P_k)`` traitée par le helper commun
``intercooler_common`` (vapeur saturée imposée dans la bande) ;
``None`` impose la température telle quelle (spécification
pure, branche limite mesurée du solveur).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyNStageResult | SI | COP électrique, puissance totale des compresseurs (W), chaleur rejetée au condenseur (W, positive), duties d'échangeur par étage (W, tuple de N−1 valeurs, positives quand ils refroidissent ; tuple vide si N = 1), débit massique unique (kg/s), 2N+2 points d'état. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP, lui, est intensif. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie de chaque
composant, valve isenthalpique, compresseurs à eta_s
constant, échangeurs à pr=1, propriétés du fluide par TESPy
(CoolProp en interne). COP = Q_evaporateur / somme des
puissances compresseur (grandeurs TESPy).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pressions
intermédiaires imposées (aucune perte dans les échangeurs,
pr=1) ; sortie de chaque échangeur imposée à la température
commune T_int_out_K, chaleur rejetée hors boucle ; réseau
TESPy en unités SI ; énergies cinétique/potentielle
négligées ; résolution au débit de référence de 1 kg/s puis
échelle linéaire (le réseau partage le pas de différences
finies commun du paquet).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/n_stage_intercooler_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que les autres
constructions du paquet). Aucune borne haute sur N ici (la
maison n'en impose pas ; la couche API borne les ressources).
Les bornes fines de faisabilité (pressions strictement entre
les saturations, T_int_out entre chaque Tsat(P_k) et chaque
température de refoulement) relèvent de l'enveloppe, qui
applique la même politique que la maison.

**Statuts**

infeasible si un paramètre requis manque, si eta_is est hors
(0, 1], si n_stages n'est pas un entier >= 1, si
T_int_out_K est non finie, si les pressions intermédiaires
sont incomplètes, interdites (N = 1), non finies,
non positives ou non croissantes, si Q_evap <= 0 ou si
T_cond <= T_evap ; out_of_domain si T_evap est sous le point
triple ; not_converged si le solveur TESPy échoue ou ne
converge pas, ou si une aspiration de compresseur n'est pas
de la vapeur après résolution (garde commune du module
``intercooler_common`` ; raison explicite, aucun nombre).
Les types faux des paramètres lèvent TypeError.

**Références**

``cycles/n_stage_intercooler.py`` (même physique, référence
de parité) ; ``cycles_tespy/two_stage_intercooler_ref.py``
(protocole commun, cas N = 2) ;
``cycles_tespy/simple_stage_ref.py`` (cas N = 1) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
