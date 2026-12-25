# r718_cycles.cycles_tespy.c1_return_pump

Module : `backend/r718_cycles/cycles_tespy/c1_return_pump.py`

<!-- GENERATED:begin -->
## `class C1ReturnPumpNetwork`

Réseau TESPy V2 assemblé (non résolu) et références typées des objets.

## `class C1ReturnPumpResult`

Résultat C1-V2 : aucun nombre tant que status != "ok" (règle n°5).

## `def build_c1_return_pump_network(conditions: Conditions, *, ejector_model: str | type[EjectorBase], ejector_params: Mapping[str, float], eta_is: float, pump_pr: float, pump_eta_s: float, return_pump_eta_s: float, discharge_to_evap_pressure_ratio: float) -> C1ReturnPumpNetwork`

Construit le réseau TESPy V2 (repompage vers le condenseur) sans résoudre.

Assembler le Network TESPy de la variante V2 (séparateur à
l'équilibre, compresseur, pompe de retour vers le condenseur,
mélange et partage du débit condensé, détente d'alimentation
évaporateur) en choisissant librement le modèle d'éjecteur
enregistré par son identifiant (``TESPY_EJECTOR_COMPONENTS``)
ou sa sous-classe ``EjectorBase``, puis imposer ``p_d`` et les
rendements requis. Les références typées des composants et
connexions sont conservées dans l'objet retourné (le Network
TESPy n'expose pas de tables d'objets directes).

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K, T_cond_K > T_evap_K,
T_evap_K >= point triple) ;
ejector_model (str enregistré dans ``TESPY_EJECTOR_COMPONENTS``
— par ex. ``elbel_0d`` ou ``hem_constant_pressure`` — ou
sous-classe concrète de ``EjectorBase``) ;
ejector_params (Mapping[str, float], 1 : paramètres requis du
modèle choisi — ``eta`` dans [0, 1] pour Elbel ;
``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` dans (0, 1] pour
HEM) ;
eta_is (1, compresseur, dans (0, 1]) ;
pump_pr (1, pompe primaire motrice, fini strictement > 1) ;
pump_eta_s (1, pompe primaire motrice, dans (0, 1]) ;
return_pump_eta_s (1, pompe de retour du liquide séparé vers
le condenseur, dans (0, 1]) ;
discharge_to_evap_pressure_ratio (1, rapport ``p_d / p_evap``
imposé, fini strictement > 1 et tel que ``p_d < p_cond``).
```

**Sorties (unités)**

```text
C1ReturnPumpNetwork : ``network`` (unités SI : K, Pa, J/kg, W,
kg/s), composants TESPy typés et dictionnaire ``conns`` des 13
connexions (étiquettes uniques en anglais).
```

**Équations**

```text
Celles des composants TESPy : bilans de masse et d'énergie de
chaque composant ; modèle d'éjecteur choisi (résidu de pression
ou corrélation Elbel 0D en forme produit) qui ferme ``w`` à
``p_d`` imposée ; séparateur à l'équilibre ; compresseur à
``eta_s`` ; pompe motrice à ``pr`` et ``eta_s`` ; pompe de
retour à ``eta_s`` refoulant à ``p_cond`` (l'égalité de
pression du mélange et du condenseur ferme ``p_ret_out =
p_cond`` sans surdéterminer) ; détendeur isenthalpique ;
échangeurs à ``pr=1``.
```

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
échangeurs ; fluide eau pur (R718) ; énergies cinétique et
potentielle négligées (composants TESPy standards) ; résolution
au débit secondaire de référence 1 kg/s puis échelle linéaire
(réseau intensif, aucun composant dimensionné).

**Limites**

Variante V2 uniquement (V1 reste dans ``c1_precompression.py``
comme référence de parité) ; valeurs initiales TESPy simples
sans amorçage dédié ; en V2 ``p_d`` doit rester strictement
compris entre ``p_evap`` et ``p_cond`` pour que le compresseur
et la pompe de retour travaillent dans le sens physique.

**Statuts**

Lève ``TypeError`` pour un type faux, ``KeyError`` pour un
identifiant ``ejector_model`` inconnu, ``ValueError`` pour des
températures hors domaine ou des paramètres hors bornes. Les
fonctions de niveau cycle traduisent ces erreurs en statuts.

**Références**

docs/RECOMMANDATION_TESPY.md (pré-compression, retour du liquide
séparé) ; Elbel & Hrnjak (2008), ``# TODO: verify source`` ;
cycles_tespy/c1_precompression.py (variante V1 de parité).

## `def run_c1_return_pump_tespy(conditions: Conditions, params: Mapping[str, float | str]) -> C1ReturnPumpResult`

Résout le cycle C1-V2 (pré-compression, repompage vers le condenseur) en TESPy.

Valider les conditions et paramètres requis, construire le réseau
V2 via ``build_c1_return_pump_network`` (modèle d'éjecteur
choisi par ``params['ejector_model']``), résoudre avec les
valeurs initiales TESPy simples, vérifier le modèle d'éjecteur
et la garde de seconde loi à la solution convergée, contrôler la
positivité physique des débits/puissances, puis appliquer la
mise à l'échelle linéaire des débits et puissances vers
``Q_evap_W``. Le COP électrique est calculé et renvoyé tel quel,
sans comparaison à un seuil.

**Entrées (unités)**

```text
conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
params (Mapping[str, float | str]), tous requis sans défaut :
``ejector_model`` (str enregistré dans
``TESPY_EJECTOR_COMPONENTS``, par ex. ``elbel_0d`` ou
``hem_constant_pressure``) ; ``eta_is``,
``pump_eta_s``, ``return_pump_eta_s`` (1, dans (0, 1]) ;
``pump_pr`` (1, fini > 1, fixture C1 1,05 # TODO: verify source) ;
``discharge_to_evap_pressure_ratio`` (1, fini > 1, tel que
``p_d < p_cond``) ; paramètres requis du modèle d'éjecteur
(``eta`` dans [0, 1] pour Elbel ; ``eta_nozzle``, ``eta_mix``,
``eta_diffuser`` dans (0, 1] pour HEM — fixtures côté tests
``# TODO: verify source``).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| C1ReturnPumpResult | SI | statut et raison ; en ``ok`` : modèle d'éjecteur, taux d'entraînement ``w`` (1), pression de décharge ``p_d`` (Pa), rapport ``p_d / p_evap`` (1), COP électrique (compresseur + pompe motrice + pompe de retour, 1), puissances compresseur/pompes (W), chaleur évaporateur (W, imposée = Q_evap_W) et chaleur condenseur rejetée (W, positive), diagnostics (débits massiques en kg/s, excédent entropique de seconde loi en J/(kg K)) et avertissements du modèle ; hors ``ok``, tous les champs numériques sont ``None`` et ``diagnostics`` est vide (règle n°5). |

**Équations**

```text
Celles du réseau V2 (voir ``build_c1_return_pump_network``).
Contrôle post-convergence : ``ejector.model_at_solution()`` plus
garde de seconde loi ``(1+w)*s_out >= s_m + w*s_s`` (tolérance
relative 1e-9). Bilan global vérifiable :
``Q_evap + P_comp + P_motive_pump + P_return_pump = Q_cond`` ;
``COP = Q_evap / (P_comp + P_motive_pump + P_return_pump)``.
```

**Hypothèses**

Mêmes hypothèses physiques que ``build_c1_return_pump_network`` ;
valeurs initiales TESPy simples (sans stratégie d'amorçage
dédiée) ; aucune comparaison du COP à des seuils externes.

**Limites**

Spike non enregistré dans TOPOLOGIES ni exposé par l'API. Les
valeurs initiales simples peuvent échouer à converger près des
limites de domaine ou à fort rapport ``p_d / p_evap`` (mesuré
et retourné honnêtement en ``not_converged``, valeurs initiales
dédiées à traiter ultérieurement).

**Statuts**

``infeasible`` si un paramètre manque, si ``ejector_model`` est
inconnu, si un rendement est hors bornes, si ``pump_pr <= 1``,
si ``discharge_to_evap_pressure_ratio <= 1`` ou ``p_d >= p_cond``,
si ``Q_evap_W <= 0``, si ``T_cond_K <= T_evap_K`` ou si le
modèle d'éjecteur / la seconde loi rejette la solution convergée
(aucun nombre renvoyé) ; ``out_of_domain`` si ``T_evap_K`` est
sous le point triple ou si une propriété sort du domaine du
backend ; ``not_converged`` si le solveur TESPy échoue, ne
converge pas ou renvoie des grandeurs non finies / de signe non
physique. Les types faux lèvent ``TypeError``.

**Références**

docs/RECOMMANDATION_TESPY.md (pré-compression, retour du liquide
séparé) ; Elbel & Hrnjak (2008), ``# TODO: verify source`` ;
cycles_tespy/c1_precompression.py (variante V1 de parité).
<!-- GENERATED:end -->
