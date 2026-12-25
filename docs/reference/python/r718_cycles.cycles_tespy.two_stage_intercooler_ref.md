# r718_cycles.cycles_tespy.two_stage_intercooler_ref

Module : `backend/r718_cycles/cycles_tespy/two_stage_intercooler_ref.py`

<!-- GENERATED:begin -->
## `class TespyTwoStageResult`

Résultat du réseau TESPy deux-étages : nombres seulement si ok.

## `def run_two_stage_intercooler_tespy(conditions: Conditions, params: Mapping[str, float], *, saturation_tol_K: float | None = None) -> TespyTwoStageResult`

Résout le deux-étages à échangeur fermé avec un réseau TESPy.

Construire le Network TESPy du cycle à deux étages, imposer
les spécifications (vapeur saturée en sortie d'évaporateur,
pression intermédiaire P_int en sortie du compresseur 1,
température T_int_out en sortie d'échangeur, liquide saturé
en sortie de condenseur, débit de référence en entrée de
cycle, rendement isentropique des deux compresseurs),
résoudre par le solveur TESPy sans aucun calcul de cycle
maison, puis mettre débits et puissances à l'échelle
linéaire de la capacité demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : eta_is (1, requis, dans (0, 1], sans défaut),
P_int_Pa (Pa, requis, fini strictement positif),
T_int_out_K (K, requis, fini) ; ``saturation_tol_K`` (K,
défaut None) : demi-largeur de la bande de saturation
autour de ``Tsat(P_int_Pa)`` traitée par le helper commun
``intercooler_common`` (vapeur saturée imposée dans la
bande) ; ``None`` impose la température telle quelle
(spécification pure, branche limite mesurée du solveur).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyTwoStageResult | SI | COP électrique, puissance totale des compresseurs (W), chaleur rejetée au condenseur (W, positive), duty de l'échangeur intermédiaire (W, positif quand il refroidit), débit massique unique (kg/s), six points d'état. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP, lui, est intensif. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie de chaque
composant, valve isenthalpique, compresseurs à eta_s
constant, échangeurs à pr=1, propriétés du fluide par TESPy
(CoolProp en interne). COP = Q_evaporateur / (P_comp1 +
P_comp2) (grandeurs TESPy).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pression
intermédiaire imposée à P_int (aucune perte dans
l'échangeur, pr=1) ; sortie d'échangeur imposée à
T_int_out_K, chaleur rejetée hors boucle ; réseau TESPy en
unités SI ; énergies cinétique/potentielle négligées ;
résolution au débit de référence de 1 kg/s puis échelle
linéaire (le réseau partage le pas de différences finies
commun du paquet).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/two_stage_intercooler_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que
``simple_stage_ref``). Les bornes fines de faisabilité
(P_int entre les saturations, T_int_out entre Tsat(P_int)
et la température de refoulement du 1er étage) relèvent de
l'enveloppe, qui applique la même politique que la maison.

**Statuts**

infeasible si un paramètre requis manque, si eta_is est hors
(0, 1], si P_int_Pa est non fini ou non positif, si
T_int_out_K est non finie, si Q_evap <= 0 ou si
T_cond <= T_evap ; out_of_domain si T_evap est sous le point
triple ; not_converged si le solveur TESPy échoue ou ne
converge pas, ou si une aspiration de compresseur n'est
pas de la vapeur après résolution (garde commune du
module ``intercooler_common`` ; raison explicite, aucun
nombre).
Les types faux des paramètres lèvent TypeError.

**Références**

``cycles/two_stage_intercooler.py`` (même physique, référence
de parité) ; ``cycles_tespy/simple_stage_ref.py`` (protocole
de résolution commun) ; ``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
