# r718_cycles.cycles_tespy.ejector_boost_ref

Module : `backend/r718_cycles/cycles_tespy/ejector_boost_ref.py`

<!-- GENERATED:begin -->
## `class TespyEjectorBoostResult`

Résultat du réseau TESPy hybride : nombres seulement si ok.

``state_points`` ne contient que les points du réseau (1, 2, 5, 6,
7, 8, 9) ; ``ejector_point`` est le point éjecteur réévalué à la
solution (états internes 3 et 4, vitesses, pression de décharge du
modèle) — il est ``None`` hors ``ok``. Le COP porté ici est le COP
électrique seul (la chaleur du générateur est rapportée à part,
comme chez la maison).

## `def run_ejector_boost_tespy(conditions: Conditions, params: Mapping[str, float], fluid: str = 'water') -> TespyEjectorBoostResult`

Résout le cycle hybride compresseur + éjecteur avec un réseau TESPy.

Construire le réseau TESPy (générateur, évaporateur, éjecteur
HEM à pression constante, compresseur à rendement isentropique
constant, condenseur, division du condensat entre pompe de
retour et détendeur, fermé par un CycleCloser), imposer les
spécifications (vapeur motrice saturée à ``T_gen`` ou
surchauffée de ``motive_superheat_K``, vapeur aspirée saturée à
``T_evap``, pression intermédiaire ``P_mid`` en sortie
d'éjecteur, liquide saturé en sortie de condenseur, débit de
référence 1 kg/s sur l'aspiration, rendements), résoudre par le
solveur TESPy sans aucun calcul de cycle maison, garde
post-résolution (aspirations vapeur, entrée compresseur sèche),
réévaluation du modèle d'éjecteur à la solution, puis mise à
l'échelle linéaire des débits et puissances vers la capacité
demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
``eta_diffuser``, ``eta_pump`` (1, requis, dans (0, 1], sans
défaut), ``T_gen_K`` (K, requis), ``P_mid_Pa`` (Pa, requis,
fini et strictement entre les pressions de saturation
d'évaporateur et de condenseur), ``motive_superheat_K`` (K,
optionnel, défaut 0, fini et >= 0).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespyEjectorBoostResult | SI | COP électrique (1), ``Q_gen`` (W, chaleur motrice), puissances compresseur et pompe séparées (W), chaleur rejetée au condenseur (W, positive), débits moteur, aspiré et compresseur (kg/s), taux d'entraînement (1) issu des bilans du réseau, points d'état du réseau 1, 2, 5, 6, 7, 8, 9 et point éjecteur réévalué à la solution. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP électrique et ``w`` sont intensifs. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie des
échangeurs, de l'éjecteur (masse totale, énergie adiabatique,
résidu de pression du modèle HEM (E1)-(E12) par le composant
``HemConstantPressureEjector``), du compresseur à ``eta_s``
constant entre ``P_mid`` et la pression condenseur propagée par
le nœud de sortie, de la pompe et du détendeur isenthalpique ;
échangeurs à ``pr = 1`` ; propriétés du fluide par TESPy
(CoolProp en interne). COP électrique =
``Q_evap / (W_comp + W_pump)`` (grandeurs TESPy).
```

**Hypothèses**

Vapeur motrice saturée à ``T_gen`` (ou surchauffée à pression
de saturation du générateur), vapeur aspirée saturée à
``T_evap``, condensat saturé liquide à ``T_cond``, aucune
perte de pression hors éjecteur et compresseur (``pr = 1`` sur
les échangeurs, dont la pression de sortie moteur est celle du
générateur) ; réseau TESPy en unités SI ; résolutions au débit
de référence sur l'aspiration puis échelle linéaire (le réseau
partage le pas de différences finies commun du paquet, imposé
sur toutes les connexions avant la première résolution) ; la
phase du port moteur de l'éjecteur suit l'état moteur réel
imposé (composant de base), ce qui couvre les deux branches
saturée et surchauffée.

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/ejector_boost_tespy.py`` enregistrée dans TOPOLOGIES.
Rendements constants sans carte ; validité de l'échelle
linéaire limitée à l'absence de composant dimensionné dans le
réseau (les sections éjecteur sont dimensionnées après
résolution, côté enveloppe). Ce module ne décide jamais seul
de l'infaisabilité physique : un échec de résolution y vaut
``not_converged`` ; la preuve explicite d'infaisabilité
(absence de racine aux bornes de recherche, entrée compresseur
humide sur toute racine possible) relève de l'enveloppe, qui
seule connaît la politique de statuts du contrat.

**Statuts**

``infeasible`` si un paramètre requis manque, si un rendement
est hors (0, 1], si la surchauffe motrice est négative, si
``P_mid`` est hors de l'intervalle strict (P_evap, P_cond), si
``P_gen <= P_mid``, si Q_evap <= 0 ou si T_cond <= T_evap ;
``out_of_domain`` si T_evap ou T_gen est sous le point triple
ou si une pression de saturation est hors domaine backend ;
``not_converged`` si le solveur TESPy échoue ou ne converge
pas, si une aspiration ou le port moteur n'est pas de la vapeur
après résolution, si l'entrée compresseur (point 5) est
humide — raison portant la phrase ``wet compression not
modeled``, que l'enveloppe traduit en ``infeasible`` seulement
sur preuve aux bornes —, si le modèle réévaluant la solution
répond autre chose que ``ok``, ou si les grandeurs extraites
sont non finies. Les types faux des paramètres lèvent
TypeError.

**Références**

``cycles/ejector_boost.py`` (même physique, référence de
parité, fermeture (E18)) ; ``cycles_tespy/steam_jet_ref.py``
(construction voisine sans compresseur) ;
``cycles_tespy/simple_stage_ref.py`` (compresseur) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
