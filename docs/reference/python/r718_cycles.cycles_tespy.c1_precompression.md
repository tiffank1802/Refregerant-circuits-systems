# r718_cycles.cycles_tespy.c1_precompression

Module : `backend/r718_cycles/cycles_tespy/c1_precompression.py`

<!-- GENERATED:begin -->
## `class C1ValveNetwork`

Réseau TESPy V1 assemblé (non résolu) et références typées des objets.

## `class C1ValveResult`

Résultat C1-V1 : aucun nombre tant que status != "ok" (règle n°5).

## `def build_c1_valve_network(conditions: Conditions, *, ejector_model: str | type[EjectorBase] = DEFAULT_TESPY_EJECTOR_MODEL_ID, ejector_params: Mapping[str, float], eta_is: float, pump_pr: float, pump_eta_s: float, fluid: str = 'water') -> C1ValveNetwork`

Construit le réseau TESPy V1 (retour par détente) sans résoudre.

Assembler le Network TESPy de la variante V1 avec le composant
éjecteur sélectionné dans le registre TESPy (HEM à pression
constante par défaut, Elbel 0D en option), les états saturés
imposés aux échangeurs, le débit de référence en entrée de
cycle et les rendements fournis. La pression de décharge de
l'éjecteur reste un résultat du réseau résolu.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K) ; ``ejector_model``
(identifiant du registre TESPy ou sous-classe ``EjectorBase``) ;
``ejector_params`` (paramètres du composant : ``eta_nozzle``,
``eta_mix``, ``eta_diffuser`` pour le HEM, ``eta`` pour Elbel) ;
``eta_is`` et ``pump_eta_s`` (1, dans (0, 1]) ; ``pump_pr``
(1, fini strictement supérieur à 1).
```

**Sorties (unités)**

```text
``C1ValveNetwork`` : réseau non résolu, éjecteur et connexions
typées (clés ``ev_in``, ``ev_out``, ``ej_out``, ``sep_vapor``,
``comp_out``, ``cond_out``, ``pump_out``, ``sep_liquid``,
``valve_out``).
```

**Équations**

```text
Celles des composants TESPy assemblés ; aucune résolution ici.
```

**Hypothèses**

Celles du module : sorties saturées aux échangeurs, ``pr`` = 1
sur les échangeurs, débit de référence de 1 kg/s en ``ev_in``,
pompe primaire à ``pr`` et ``eta_s`` imposés.

**Limites**

Construction seule : la convergence, la garde de seconde loi et
la mise à l'échelle appartiennent aux fonctions de niveau cycle
(``run_c1_valve_tespy`` et l'enveloppe ``ejector_expansion``).

**Statuts**

``TypeError``/``ValueError`` si un paramètre est d'un type faux,
non fini, hors bornes, ou si le modèle d'éjecteur est inconnu
du registre ; les fonctions de niveau cycle traduisent ces
erreurs en statuts.

**Références**

``cycles_tespy/c1_return_pump.py`` (patron du constructeur V2) ;
``components/ejector_tespy/registry.py``.

## `def run_c1_valve_tespy(conditions: Conditions, params: Mapping[str, float], *, ejector_model: str = DEFAULT_TESPY_EJECTOR_MODEL_ID, fluid: str = 'water') -> C1ValveResult`

Résout le cycle C1-V1 (pré-compression, retour par détente) en TESPy.

Construire le Network TESPy de la variante V1, imposer les
spécifications (états saturés aux échangeurs, débit de référence,
rendements, rapports de pression des échangeurs et de la pompe
primaire), résoudre sans aucun calcul de cycle maison, puis
mettre débits et puissances à l'échelle linéaire de la capacité
demandée. Le taux d'entraînement et le rapport de pression
d'éjecteur livrés sont ceux du réseau résolu (parité visée avec
``run_ejector_expansion``, voir le test de parité C1a).

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params, tous requis : eta_is, pump_eta_s (1, dans (0, 1]) ;
pump_pr (1, réel strictement supérieur à 1 — fixture C1 1,05
# TODO: verify source ; à pr=1 le post-traitement TESPy divise
par zéro) ; rendements de l'éjecteur sélectionné : eta_nozzle,
eta_mix, eta_diffuser (1, dans (0, 1]) pour le modèle par défaut
``hem_constant_pressure``, ou ``eta_elbel`` (1, dans [0, 1])
pour ``elbel_0d`` (argument ``ejector_model``).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| C1ValveResult | SI | taux d'entraînement w = m_sec/m_pri (1) ; rapport de pression d'éjecteur p_d/p_evap (1) ; COP électrique (compresseur + pompe primaire, intensif) ; puissance compresseur et pompe (W) ; chaleur évaporateur (W, imposée = Q_evap_W) et chaleur condenseur rejetée (W, positive) — débits et puissances extensives mis à l'échelle de Q_evap_W ; statut + raison. |

**Équations**

```text
Celles des composants TESPy : bilans masse/énergie de chaque
composant ; éjecteur P2b (HEM) avec sa contrainte de pression de
décharge adossée au modèle maison, éq. (E3)/(E6)/(E10) ; flash
du séparateur à l'équilibre (états saturés, égalité de pression,
bilans) ; l'identité (E19) x_sep = 1/(1+w) émerge des bilans et
de l'équation du modèle, elle n'est pas imposée ; valve
isenthalpique ; pompe à pr et eta_s ; échangeurs à pr=1 ;
compresseur à eta_s. COP = Q_evap / (P_compresseur + P_pompe).
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
échangeurs ; fluide eau pur (R718) ; énergies cinétique et
potentielle négligées (composants TESPy standards) ; primaire
pompé depuis le condenseur avec pump_pr>1 (montée imposée par
le paramètre, pas par une courbe de pompe) ; aucune perte entre
éjecteur et séparateur ; réseau en unités SI ; résolution au
débit de référence de 1 kg/s puis échelle linéaire (le réseau
n'a aucun composant dimensionné — même protocole que
``simple_stage_ref``).

**Limites**

Construction interne du solveur TESPy : le cycle enregistré
``ejector_expansion`` passe par l'enveloppe
``cycles/ejector_expansion_tespy.py`` adossée au constructeur
public ``build_c1_valve_network``. Variante V1 uniquement —
ni la variante repompage (V2) ni la
spécification directe de p_d ne sont couvertes ici. En V1, p_d
est un résultat du réseau : le test de seuils « à rapport de
pression 1,3 » ne s'applique qu'à V2 (arbitrage C1/D2). Pas de
valeurs initiales dédiées (à venir) ; les points d'état ne sont
pas exposés dans le résultat.

**Statuts**

infeasible si un paramètre requis manque, si un rendement est
hors (0, 1], si pump_pr <= 1 ou non fini, si Q_evap <= 0 ou si
T_cond <= T_evap ; out_of_domain si T_evap est sous le point
triple ; not_converged si le solveur TESPy échoue, ne converge
pas, ou si la solution extraite est non finie / à débit primaire
non positif (raison = message, aucun nombre masqué).
Les types faux des paramètres lèvent TypeError.

**Références**

docs/RECOMMANDATION_TESPY.md (pré-compression, retour du
liquide séparé) ; cycles/ejector_expansion.py (EERC maison,
source de la parité) ; docs/ejector_model.md (E3, E6, E10, E19).
<!-- GENERATED:end -->
