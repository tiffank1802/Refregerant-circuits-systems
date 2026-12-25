# r718_cycles.cycles_tespy.steam_jet_ref

Module : `backend/r718_cycles/cycles_tespy/steam_jet_ref.py`

<!-- GENERATED:begin -->
## `class TespySteamJetResult`

Résultat du réseau TESPy à jet de vapeur : nombres seulement si ok.

``state_points`` ne contient que les points du réseau (1, 3, 5, 6,
7, 8) ; ``ejector_point`` est le point éjecteur réévalué à la
solution (états internes 2 et 4, vitesses, pression de décharge du
modèle) — il est ``None`` hors ``ok``.

## `def run_steam_jet_tespy(conditions: Conditions, params: Mapping[str, float]) -> TespySteamJetResult`

Résout le cycle à jet de vapeur mono-éjecteur avec un réseau TESPy.

Construire le réseau TESPy (générateur, évaporateur, éjecteur
HEM à pression constante, condenseur, division du condensat
entre pompe de retour et détendeur, fermé par un CycleCloser),
imposer les spécifications (vapeur motrice saturée à
``T_gen`` ou surchauffée de ``motive_superheat_K``, vapeur
aspirée saturée à ``T_evap``, liquide saturé en sortie de
condenseur, débit de référence 1 kg/s sur l'aspiration,
rendements éjecteur et pompe), résoudre par le solveur TESPy
sans aucun calcul de cycle maison, garde post-résolution
(aspiration vapeur), réévaluation du modèle d'éjecteur à la
solution, puis mise à l'échelle linéaire des débits et
puissances vers la capacité demandée.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params : ``T_gen_K`` (K, requis), ``eta_nozzle``,
``eta_mix``, ``eta_diffuser``, ``eta_pump`` (1, requis, dans
(0, 1], sans défaut), ``motive_superheat_K`` (K, optionnel,
défaut 0, fini et >= 0).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| TespySteamJetResult | SI | COP thermique (1), ``Q_gen`` (W, chaleur motrice positive), puissance pompe (W), chaleur rejetée au condenseur (W, positive), débits moteur et aspiré (kg/s), taux d'entraînement (1) issu des bilans du réseau, points d'état du réseau 1, 3, 5, 6, 7, 8 et point éjecteur réévalué à la solution. Débits et puissances sont les valeurs de référence multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP et ``w`` sont intensifs. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie des
échangeurs, de l'éjecteur (masse totale, énergie adiabatique,
résidu de pression du modèle HEM (E1)-(E12) par le composant
``HemConstantPressureEjector``), de la pompe et du détendeur
isenthalpique ; échangeurs à ``pr = 1`` ; propriétés du fluide
par TESPy (CoolProp en interne). COP thermique =
``Q_evap / Q_gen`` (grandeurs TESPy).
```

**Hypothèses**

Vapeur motrice saturée à ``T_gen`` (ou surchauffée à pression
de saturation du générateur), vapeur aspirée saturée à
``T_evap``, condensat saturé liquide à ``T_cond``, aucune
perte de pression hors éjecteur (``pr = 1`` sur les
échangeurs, dont la pression de sortie moteur est celle du
générateur) ; réseau TESPy en unités SI ; résolutions au
débit de référence sur l'aspiration puis échelle linéaire (le
réseau partage le pas de différences finies commun du paquet,
imposé sur toutes les connexions avant la première
résolution) ; la phase du port moteur de l'éjecteur suit
l'état moteur réel imposé (composant de base), ce qui couvre
les deux branches saturée et surchauffée.

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/steam_jet_tespy.py`` enregistrée dans TOPOLOGIES.
Rendements constants sans carte ; validité de l'échelle
linéaire limitée à l'absence de composant dimensionné dans le
réseau (les sections éjecteur sont dimensionnées après
résolution, côté enveloppe). Ce module ne décide jamais seul
de l'infaisabilité physique : un échec de résolution y vaut
``not_converged`` ; la preuve explicite d'infaisabilité par
évaluations directes du modèle d'éjecteur relève de
l'enveloppe, qui seule connaît la politique de statuts du
contrat.

**Statuts**

``infeasible`` si un paramètre requis manque, si un rendement
est hors (0, 1], si la surchauffe motrice est négative, si
Q_evap <= 0 ou si T_cond <= T_evap ; ``out_of_domain`` si
T_evap ou T_gen est sous le point triple ou si la pression de
saturation du générateur est hors domaine ; ``not_converged``
si le solveur TESPy échoue ou ne converge pas, si une
aspiration n'est pas de la vapeur après résolution, si le
modèle réévaluant la solution converge répond autre chose que
``ok``, ou si les grandeurs extraites sont non finies. Les
types faux des paramètres lèvent TypeError.

**Références**

``cycles/steam_jet.py`` (même physique, référence de parité,
fermeture (E17)) ; ``cycles/ejector_expansion_tespy.py``
(même patron pour les points internes d'éjecteur) ;
``cycles_tespy/n_stage_flash_ref.py`` (construction voisine) ;
``docs/RECOMMANDATION_TESPY.md``.
<!-- GENERATED:end -->
