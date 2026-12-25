# Vue d'ensemble du projet — Plateforme R718 (Eau) de comparaison de cycles frigorifiques

**Langue** : Français · **Contrat JSON** : `1.0` (`docs/contract.md`) · **Version package** : `r718_cycles` `0.1.0` (`r718-cycles-backend`) · **Interface** : `r718-frontend` `0.1.0`

---

## 1. Synthèse exécutive

Ce dépôt implémente une **plateforme interactive de simulation et de comparaison de cycles frigorifiques utilisant l'eau (`R718`) comme fluide frigorigène**, destinée aux applications de **refroidissement industriel** et de **refroidissement de datacenters**.

Le périmètre actuellement implémenté (contrat JSON v1.0) repose sur une architecture strictement découpée :
- **Cœur physique pur (`backend/r718_cycles/`)** : 29 fichiers Python s'appuyant sur `CoolProp` (isolé derrière le protocole `PropertyBackend` dans `props.py`), modélisant **8 topologies de cycles R718** (compression mono-étagée, bi-étagée à ballon flash ou échangeur intermédiaire, cascades à $N$ étages flash ou refroidissement intermédiaire, cycle thermique à éjecteur vapeur, cycle à détente par éjecteur et cycle hybride compresseur + éjecteur), complétés par des critères transversaux (exergie, énergie primaire, ratio de Carnot, dimensionnement compresseur/éjecteur), l'optimisation de pression intermédiaire $P_{\text{int}}$ (`SciPy`) et les balayages paramétriques / cartes de sélection (`pandas`).
- **Couche API HTTP (`backend/api/`)** : 21 fichiers Python exposant **10 routes FastAPI sous `/api/v1`**, validant les entrées avec Pydantic v2, sérialisant les graphes de circuit et résultats au format contrat v1.0, avec cache local LRU, timeout asynchrone, journalisation JSON structurée et lecture de cartes précalculées.
- **Interface web (`frontend/`)** : application React 19 / TypeScript strict 5.9 / Vite 7 utilisant `@xyflow/react` (graphe piloté par l'API), `Zustand` 5 (état et anti-concurrence par `AbortController` + debounce), des diagrammes $p$-$h$ et $T$-$s$ rendus directement en `<svg>` natif, une page de comparaison multi-topologies (jusqu'à 8 circuits groupés par `cop_basis`) et une page de visualisation des cartes de sélection.
- **Outillage et validation** : 9 scripts d'exemples (`backend/examples/`), 4 scripts de génération offline (`scripts/`), 28 modules de tests Python + 22 fichiers JSON golden (`backend/tests/`), ainsi que 2 suites Vitest côté frontend.

### Résultats vérifiés des suites de tests

| Composant | Commande exécutée | Résultat observé |
|---|---|---|
| Backend (`pytest`) | `cd backend && uv run pytest -q` | **`387 passed, 1 warning`** (dépréciation `httpx`/`starlette.testclient`) |
| Frontend (typage) | `cd frontend && npm run typecheck` | **`tsc --noEmit` : succès (0 erreur)** |
| Frontend (tests unitaires) | `cd frontend && npm test` | **`2 test files, 16 tests passed`** (`units.test.ts` : 6, `store.test.ts` : 10) |
| Smoke test contrat E2E | `cd frontend && npm run smoke:contract` | Script prêt (`scripts/contract_smoke.ts`) ; requiert un serveur `uvicorn` actif sur `http://localhost:8000/api/v1` |

---

## 2. Objectif du projet et contraintes physiques de l'eau (R718)

### 2.1 Objectif applicatif

L'objectif est de fournir un banc de comparaison rigoureux, reproductible et transparent entre architectures thermodynamiques à eau (R718) pour le refroidissement industriel et les datacenters (niveaux d'évaporation typiques de 5 °C à 25 °C, condensation de 25 °C à 50 °C dans les balayages actuels), afin d'identifier :
- les performances énergétiques et exergétiques,
- les contraintes technologiques de dimensionnement (nombre de roues centrifuges, nombre de Mach périphérique, température de refoulement, débit volumique d'aspiration, géométrie 1D d'éjecteur),
- les domaines de pertinence entre cycles **électriques**, **thermiques** et **hybrides**.

### 2.2 Faits physiques spécifiques à l'eau (R718) (`AGENTS.md`)

1. **Très basses pressions et volume spécifique massif** :
   - À $T_{\text{evap}} = 5\ ^\circ\text{C}$ ($278{,}15\ \text{K}$), la pression de saturation est d'environ **$872{,}6\ \text{Pa}$ ($\approx 0{,}87\ \text{kPa}$)** et à $45\ ^\circ\text{C}$ d'environ **$9{,}595\ \text{kPa}$**, soit un rapport de pression global $\approx 11{,}0$.
   - La masse volumique de la vapeur saturée à $5\ ^\circ\text{C}$ est très faible ($\approx 0{,}00680\ \text{kg/m}^3$), entraînant un **débit volumique d'aspiration par kW frigorifique** très élevé ($\approx 0{,}0633\ \text{m}^3/\text{s}/\text{kW}$ en cycle simple), qui constitue la grandeur critique de dimensionnement du compresseur.
2. **Faible fraction de vapeur flash après détente isenthalpique** :
   - La détente isenthalpique du liquide saturé de $45\ ^\circ\text{C}$ à $5\ ^\circ\text{C}$ produit très peu de vapeur flash ($x_4 \approx 0{,}067$ à $5/45\ ^\circ\text{C}$). Par conséquent, l'utilisation d'un éjecteur comme organe de détente (`ejector_expansion`) est a priori attendue avec un gain faible (vérifié numériquement plutôt que présumé).
3. **Domaine de validité près du point triple ($273{,}16\ \text{K}$)** :
   - `CoolProp` extrapole silencieusement les propriétés de saturation sous le point triple (ex. $\sim 95\ \text{Pa}$ à $250\ \text{K}$) sans lever d'exception sur `saturation_pressure`. Les cycles vérifient donc explicitement `T_evap_K < 273.16` (et `T_gen_K < 273.16` pour les cycles à générateur) et retournent `status = "out_of_domain"`. Chaque appel CoolProp dans `props.py` est encapsulé et converti en `PropertyDomainError`.
4. **Non-comparabilité directe des COP (`cop_basis`)** :
   - Chaque cycle déclare `cop_basis` $\in \{\text{"electric"}, \text{"thermal"}, \text{"hybrid"}\}$.
   - Un COP électrique ($Q_{\text{evap}} / W_{\text{elec}}$), un COP thermique ($Q_{\text{evap}} / Q_{\text{gen}}$) et un COP hybride ($Q_{\text{evap}} / (W_{\text{comp}} + W_{\text{pump}})$ avec apport thermique $Q_{\text{gen}}$ non inclus dans le COP affiché) ne doivent **jamais** être classés entre eux directement. La comparaison inter-familles passe obligatoirement par le module `r718_cycles/criteria/` (rendement exergétique, énergie primaire, point d'équilibre `pe_heat_breakeven`).
5. **Portabilité future (navigateur / Pyodide / IF97 / Rust)** :
   - Tous les calculs thermodynamiques passent par le protocole `PropertyBackend` (`props.py`), les composants et cycles sont des fonctions pures sans I/O ni état global (à l'exception de caches locaux bornés `@lru_cache`), et le contrat JSON v1.0 est agnostique au transport (le client ne suppose pas que le calcul s'exécute sur un serveur).

---

## 3. Architecture globale et règles d'ingénierie

### 3.1 Architecture en couches

```text
+-----------------------------------------------------------------------------+
|  Frontend (React 19 + TS strict + Vite + @xyflow/react + Zustand + SVG)     |
|  frontend/src/ : App, store.ts, units.ts, api/client.ts, 10 composants      |
+--------------------------------------+--------------------------------------+
                                       | HTTP/JSON (contrat v1.0, /api/v1)
                                       v
+-----------------------------------------------------------------------------+
|  Couche HTTP FastAPI / Pydantic v2 (backend/api/)                           |
|  app.py, routes_{meta,simulate,water,maps}.py, service.py, validation.py,   |
|  serialization.py, schemas*.py, units.py, topology.py, presets.py, ...      |
+--------------------------------------+--------------------------------------+
                                       | Appels Python purs (types SI)
                                       v
+-----------------------------------------------------------------------------+
|  Cœur physique pur (backend/r718_cycles/)                                   |
|  types.py · props.py (CoolProp seul) · graphs.py · components/ · cycles/    |
|  criteria/ · optimization/ (SciPy seul) · sweeps/ (pandas seul)             |
+-----------------------------------------------------------------------------+
        ^                                              ^
        |                                              |
+-------+-------------------+              +-----------+----------------------+
|  Scripts offline (scripts/)|              | Exemples & Tests (backend/)      |
|  make_golden*.py,          |              | examples/step1..4b.py            |
|  build_maps.py -> output/  |              | tests/test_*.py + golden*/       |
+----------------------------+              +----------------------------------+
```

### 3.2 Règles d'ingénierie appliquées dans le code (`AGENTS.md` & `docs/contract.md`)

1. **Unités SI internes** : toutes les grandeurs manipulées par `r718_cycles/` et `api/` sont en SI (`K`, `Pa`, `J/kg`, `J/(kg K)`, `kg/m3`, `W`, `kg/s`, `m3/s`, `m2`, `m/s`, `m3/s/kW`, `m2/kW`, `m3/kg`, `1`, `-`). Les conversions d'affichage sont centralisées uniquement dans `frontend/src/units.ts`.
2. **Aucun échec masqué ni `NaN`/`Infinity`** :
   - Les statuts de cycle sont strictement `ok`, `not_converged`, `infeasible`, `out_of_domain` avec un champ `reason`.
   - Lorsqu'un cycle échoue (`status != "ok"`), tous les champs numériques de `Result` sont `None` (`null` en JSON), `state_points` est vide, et `flows` ne conserve que `Q_evap_W`. Le frontend respecte la règle #14 (`StatusPanel.tsx`, `PhDiagram.tsx`, `TsDiagram.tsx`) en n'affichant aucune valeur numérique si `status !== "ok"`.
   - En HTTP, un statut physique non-`ok` retourne **HTTP 200** ; seules les erreurs de requête/validation (4xx) et dépassements de délai (504) utilisent l'enveloppe `{"error": {"code", "message", "field"}}`.
3. **Aucune valeur de littérature inventée** :
   - Aucun rendement par défaut caché dans les composants ou cycles (`eta_is`, `eta_nozzle`, `eta_mix`, `eta_diffuser`, `eta_pump`, `T0_K`, `tip_speed_m_per_s`, `work_coefficient`, facteurs d'énergie primaire sont des entrées requises).
   - Toutes les valeurs numériques illustratives dans `presets.py`, `examples/`, `tests/` et `scripts/` portent `# TODO: verify source` et/ou `illustrative: true`, `source: null`.
4. **Isolation stricte des dépendances** (vérifiée automatiquement par `test_import_confinement` et `test_pandas_only_in_sweeps_package`) :
   - `CoolProp` : uniquement `backend/r718_cycles/props.py`.
   - `scipy` : uniquement `backend/r718_cycles/optimization/intermediate_pressure.py`.
   - `pandas` : uniquement `backend/r718_cycles/sweeps/` (`sweep.py`, `selection.py`, `maps.py`), plus le script d'exemple `examples/step4b_selection_map.py` et `tests/test_sweeps.py`.
   - `pydantic`, `fastapi`, `starlette` : uniquement `backend/api/` (plus tests et `scripts/make_golden_http.py`).
5. **Numérotation contiguë et graphes pilotés par le backend** :
   - Chaque cycle numérote ses points d'état contiguëment de `1` à `N` avec un `role` stable et déterministe (`evap_outlet`, `comp{k}_discharge`, etc.).
   - `r718_cycles/graphs.py` construit la topologie nodale (`GraphNode`, `GraphEdge`, `Graph`), et le frontend ne dessine aucun circuit en dur.
   - Conservation de la masse vérifiée sur chaque nœud réfrigérant (y compris mélangeurs, séparateurs, réservoirs flash et divisions au condenseur) dans `test_contract_graphs.py`, et bilans d'énergie vérifiés à `1e-6` relatif dans les tests de cycles.

---

## 4. Analyse complète et exhaustive du dossier `backend/` (112 fichiers)

Le répertoire `backend/` contient exactement **112 fichiers** répartis en : **3** fichiers de configuration, **29** fichiers dans `r718_cycles/`, **21** fichiers dans `api/`, **9** fichiers dans `examples/`, **28** modules `.py` de test et **22** fichiers JSON de référence dans `tests/golden*`.

### 4.1 Configuration et environnement (`backend/` racine — 3 fichiers)

| Fichier | Rôle | Détails vérifiés |
|---|---|---|
| `backend/.python-version` | Version Python épinglée | `3.12` |
| `backend/pyproject.toml` | Manifeste projet `uv` / `pytest` | `name = "r718-cycles-backend"`, `version = "0.1.0"`, `requires-python = ">=3.12,<3.13"`, dépendances (`CoolProp`, `fastapi>=0.168.3`, `pandas>=3.1.2`, `pydantic>=2.14.4`, `scipy>=1.18.1`, `uvicorn>=0.58.0`), groupe dev (`httpx>=0.29.0`, `pytest`), `[tool.uv] package = false`, `[tool.pytest.ini_options] pythonpath = ["."], testpaths = ["tests"]`. |
| `backend/uv.lock` | Verrouillage des dépendances | 424 lignes, lockfile v1 résolvant **30 paquets** (dont `coolprop 8.1.0`, `fastapi 0.168.3`, `pydantic`, `scipy`, `pandas`, `uvicorn`, `numpy`, `starlette`, `httpx`, `pytest`). |

---

### 4.2 Package cœur physique `backend/r718_cycles/` (29 fichiers `.py`)

#### 4.2.1 Racine du package (4 fichiers)

| Fichier | Rôle principal | Symboles clés |
|---|---|---|
| `backend/r718_cycles/__init__.py` | Point d'entrée du package (`__version__ = "0.1.0"`) | Utilise un chargement paresseux (`_LAZY` + `__getattr__` via `importlib.import_module`) pour exposer `Conditions`, `Result`, `StatePoint` (`r718_cycles.types`) et `TOPOLOGIES` (`r718_cycles.cycles`) sans créer de cycle d'import à l'initialisation. |
| `backend/r718_cycles/types.py` | Contrat de types partagés en unités SI | `Status` (`Literal["ok", "not_converged", "infeasible", "out_of_domain"]`), `CELSIUS_OFFSET_K = 273.15`, `_check_number`, `Conditions` (avec `from_celsius`), `StatePoint`, `Result` (avec propriété alias `COP`), `ParameterSpec`. |
| `backend/r718_cycles/props.py` | Seul consommateur de `CoolProp` | `PropertyDomainError(ValueError)`, `FluidState`, `PropertyBackend(Protocol)`, `CoolPropBackend`, `_props_si_cached` (`@lru_cache(maxsize=8192)`), `_quality_or_none` (convertit la sentinelle CoolProp `-1.0` hors `[0, 1]` en `None`), `DEFAULT_BACKEND`. Vérifie aussi `sound_speed` par `AbstractState("HEOS", "Water")` en refusant la phase liquide sur les appels `PT` à la frontière de saturation. |
| `backend/r718_cycles/graphs.py` | Constructeurs purs des graphes de circuits | `NodeType`, `GraphNode`, `GraphEdge`, `Graph`, `INTERNAL_ROLES` (`nozzle_exit`, `mixing_section` pour les 3 cycles à éjecteur), `_Builder`, `GRAPH_BUILDERS` (8 entrées), `graph_for(topology_id, params)`. Génère les graphes par boucle pour les cascades à $N$ étages. |

#### 4.2.2 Sous-package `backend/r718_cycles/components/` (4 fichiers)

| Fichier | Rôle principal | Hypothèses & Modèle |
|---|---|---|
| `components/__init__.py` | Façade du sous-package | Réexporte `compress`, `specific_work_J_per_kg`, `HEM_WARNING`, `EjectorPoint`, `EjectorSections`, `ejector_point`, `ejector_sections`. |
| `components/compressor.py` | Compression adiabatique stationnaire | Rendement isentropique constant `eta_is` $\in (0, 1]$ fourni par l'appelant ; $h_2 = h_1 + (h_{2s} - h_1)/\eta_{\text{is}}$ ; pas de perte de charge ni variation d'énergie cinétique/potentielle. Fonctions : `compress`, `specific_work_J_per_kg`. |
| `components/ejector.py` | Éjecteur 1D (modèle HEM à mélange à pression constante) | `HEM_WARNING`, `EjectorPoint`, `EjectorSections` (défini localement puis remplacé par la réexportation de `ejector_sections.py` en ligne 303), `ejector_point` (`@lru_cache(maxsize=50000)`), `_ejector_point_impl`. Hypothèses : équilibre homogène (HEM), pas de condensation hors équilibre, vitesse d'aspiration $u_s = 0$ (état d'arrêt), pas de modèle de blocage sonique du flux secondaire, pas de nombre de Mach (CoolProp refuse `speed_sound()` en diphasique), diffuseur résolu par dichotomie en $\ln(P)$ sur appels `(P, H)` pour égaler $s_{\text{mix}}$. |
| `components/ejector_sections.py` | Dimensionnement des sections de l'éjecteur | `EjectorSections`, `ejector_sections(backend, point, m_motive_kg_per_s)`. Calcule $A_{\text{throat}}$ via le flux massique maximal isentropique HEM $G_{\max} = \max \rho u$ (scan 200 points + raffinement par section dorée en $\ln(P)$), puis $A_{\text{exit}}$ et $A_{\text{mix}}$ à partir des états réels. Importe `EjectorPoint` sous `if TYPE_CHECKING:` pour éviter l'import circulaire à l'exécution avec `ejector.py`. |

#### 4.2.3 Sous-package `backend/r718_cycles/cycles/` (11 fichiers — Registre & 8 topologies)

Les utilitaires partagés :
- **`cycles/__init__.py`** : définit `CycleFn`, `CycleSpec` et le registre `TOPOLOGIES: dict[str, CycleSpec]` regroupant exactement les **8 topologies**. Chaque `ParameterSpec` de rendement porte la mention `# TODO: verify source` et `default=None`.
- **`cycles/_roots.py`** : `RootScanResult` et `find_log_roots(...)` — balayage logarithmique (défaut 40 points sur $(10^{-3}, 10]$) + dichotomie en $\ln(w)$ excluant les points invalides (`None`) sans jamais interpoler à travers une zone interdite. Partagé par `ejector_expansion` et `ejector_boost`.
- **`cycles/common.py`** : `TRIPLE_POINT_K = 273.16`, `check_param_types`, `eta_problem`, `conditions_problem`, `triple_point_problem`, `parameters_used_dict`, `failure_result`, `to_state_point`, `parse_n_stages`, `intermediate_pressures` (répartition géométrique par défaut ou surcharges complètes `P_int_1_Pa..P_int_{N-1}_Pa`).

Synthèse détaillée des **8 topologies** enregistrées dans `TOPOLOGIES` :

| `TOPOLOGY_ID` (fichier) | `cop_basis` | Points d'état (`1..N`) et rôles | Paramètres requis / optionnels | Modèle physique et hypothèses principales |
|---|---|---|---|---|
| `simple_stage` (`simple_stage.py`) | `electric` | `1..4` : `evap_outlet`, `comp1_discharge`, `cond_outlet`, `evap_inlet` | Requis : `eta_is` | Cycle mono-étagé : vapeur saturée en sortie évaporateur (`x=1`), liquide saturé en sortie condenseur (`x=0`), compression adiabatique, détente isenthalpique. `thermal_input_power_W = 0.0`. |
| `two_stage_flash_tank` (`two_stage_flash.py`) | `electric` | `1..8` : `evap_outlet`, `comp1_discharge`, `cond_outlet`, `tank1_inlet`, `tank1_liquid_out`, `tank1_vapor_out`, `comp2_discharge`, `evap_inlet` | Requis : `eta_is`, `P_int_Pa` $\in (P_{\text{evap}}, P_{\text{cond}})$ | Compression bi-étagée avec ballon flash ouvert à contact direct à $P_{\text{int}}$. Bilan du ballon : $m_3 = m_1 (h_2 - h_5)/(h_6 - h_4)$. Sorties du ballon en équilibre saturé. |
| `two_stage_intercooler` (`two_stage_intercooler.py`) | `electric` | `1..6` : `evap_outlet`, `comp1_discharge`, `intercooler1_outlet`, `comp2_discharge`, `cond_outlet`, `evap_inlet` | Requis : `eta_is`, `P_int_Pa`, `T_int_out_K` ; Opt. : `T_sink_K` | Refroidisseur intermédiaire fermé isobare à $P_{\text{int}}$ rejetant $Q_{\text{int}}$ à l'extérieur. Contrainte : $T_{\text{sat}}(P_{\text{int}}) \le T_{\text{int,out}} \le T_2$ (tolérances `1e-6` K : `SATURATION_TOL_K`, `ZERO_DUTY_TOL_K`). Avertissement `SINK_WARNING` si $T_{\text{int,out}} < T_{\text{sink}}$. |
| `n_stage_flash_cascade` (`n_stage_flash.py`) | `electric` | `1..4N` : `evap_outlet`, `comp1_discharge`, `cond_outlet`, `tank{N-1}_inlet`, puis pour $k=N-1..1$ : `tank{k}_liquid_out`, `tank{k}_vapor_out`, `comp{k+1}_discharge`, `tank{k-1}_inlet` (ou `evap_inlet` pour $k=1$) | Requis : `eta_is`, `n_stages` ($\ge 1$ entier) ; Opt. : tous `P_int_1_Pa..P_int_{N-1}_Pa` | Généralisation à $N$ étages du cycle à ballon flash. Pressions géométriques par défaut. Pour $N=1$, se réduit à `simple_stage` ; pour $N=2$ avec $P_{\text{int},1}$, reproduit `two_stage_flash_tank` à $10^{-9}$. |
| `n_stage_intercooler` (`n_stage_intercooler.py`) | `electric` | `1..2N+2` : `evap_outlet`, puis par étage $k$ : `comp{k}_discharge`, `intercooler{k}_outlet` ($k<N$), puis `cond_outlet`, `evap_inlet` | Requis : `eta_is`, `n_stages`, `T_int_out_K` (ignoré si $N=1$) ; Opt. : `T_sink_K`, tous `P_int_1_Pa..P_int_{N-1}_Pa` | Généralisation à $N$ étages du refroidisseur intermédiaire fermé (débit massique unique `m1 = ... = mN`). Pour $N=1$, `intercooler_duty_W = None` et `stage_intercooler_duties_W = ()`. |
| `steam_jet_single` (`steam_jet.py`) | `thermal` | `1..8` : `generator_outlet`, `nozzle_exit`, `evap_outlet`, `mixing_section`, `ejector_outlet`, `cond_outlet` (branchement), `pump_outlet`, `evap_inlet` | Requis : `T_gen_K`, `eta_nozzle`, `eta_mix`, `eta_diffuser`, `eta_pump` ; Opt. : `motive_superheat_K` (défaut `0.0`) | Cycle thermique pur sans compresseur. Pompe condensat incompressible $v_f(P_{\text{gen}} - P_{\text{cond}})/\eta_{\text{pump}}$. Taux d'entraînement $w$ résolu par dichotomie en $\ln(w)$ sur $(10^{-4}, 10]$ pour $P_{\text{out}}(w) = P_{\text{cond}}$. $\text{COP} = Q_{\text{evap}}/Q_{\text{gen}}$. |
| `ejector_expansion` (`ejector_expansion.py`) | `electric` | `1..9` : `evap_outlet`, `comp_discharge`, `cond_outlet`, `nozzle_exit`, `mixing_section`, `ejector_outlet`, `sep_vapor_out`, `sep_liquid_out`, `evap_inlet` | Requis : `eta_is`, `eta_nozzle`, `eta_mix`, `eta_diffuser` | Liquide du condenseur comme fluide moteur de l'éjecteur, séparateur à $P_d$, vapeur comprimée vers condenseur, liquide détendu vers évaporateur. Fermeture $x_{\text{sep}}(w) = 1/(1+w)$ via `find_log_roots` ; garde la racine à plus haut COP. Émet `FLASHING_WARNING`. |
| `ejector_boost` (`ejector_boost.py`) | `hybrid` | `1..9` : `evap_outlet`, `gen_outlet`, `nozzle_exit`, `mixing_section`, `ejector_outlet`, `comp_discharge`, `cond_outlet` (branchement), `pump_outlet`, `evap_inlet` | Requis : `eta_is`, `eta_nozzle`, `eta_mix`, `eta_diffuser`, `eta_pump`, `T_gen_K`, `P_mid_Pa` ; Opt. : `motive_superheat_K` (défaut `0.0`) | Éjecteur alimenté par générateur élevant la vapeur d'évaporateur à $P_{\text{mid}}$, suivi d'un compresseur jusqu'à $P_{\text{cond}}$. Racines $P_{\text{out}}(w) = P_{\text{mid}}$ via `find_log_roots` ; exclut la compression humide (`WET_REASON`). COP affiché électrique uniquement (`cop_basis="hybrid"`), avec `cop_thermal` et `heat_per_kW_cold` en diagnostics et `HYBRID_COP_WARNING`. |

#### 4.2.4 Sous-packages `criteria/`, `optimization/` et `sweeps/` (10 fichiers)

| Sous-package / Fichier | Rôle principal | Détails clés |
|---|---|---|
| `criteria/__init__.py` | Façade du sous-package | Exporte `TOPOLOGY_STAGE_MAP`, `CriteriaParams`, `CriteriaResult`, `evaluate_criteria`, `stage_specs_for`. |
| `criteria/core.py` | Évaluation de **20 critères transversaux** | `CriteriaParams` (inputs requis sans valeurs de littérature : `T0_K`, `primary_energy_per_electric`, `primary_energy_per_heat`, `tip_speed_m_per_s`, `work_coefficient`, `heat_source_temperature_K` optionnel), `CriteriaResult`, `evaluate_criteria`. Calcule : exergie froide/électrique/thermique (hypothèse d'apport thermique isotherme à $T_{\text{heat}}$), rendement exergétique, énergie primaire & COP primaire, ratio de Carnot (cycles électriques uniquement), débits volumiques d'aspiration évaporateur/compresseur par kW, travail spécifique total, nombre de roues continu et entier (`ceil(w_k / (psi * u_tip^2))`), Mach périphérique du 1er étage via `sound_speed`, et sections d'éjecteur par kW. |
| `criteria/stage_map.py` | Cartographie des étages de compression | `StageSpec`, `TopologyStages`, `TOPOLOGY_STAGE_MAP` (couvre les 8 topologies), `stage_specs_for(result)` (détecte dynamiquement les étages `comp{k}_discharge` pour les cascades $N$-étages). |
| `optimization/__init__.py` | Façade du sous-package | Exporte `SUPPORTED_CYCLES`, `IntermediatePressureOptimum`, `optimize_P_int`. |
| `optimization/intermediate_pressure.py` | Optimisation de $P_{\text{int}}$ (seul utilisateur de `scipy`) | `optimize_P_int(cycle_id, conditions, params, backend=None)` pour `two_stage_flash_tank` et `two_stage_intercooler`. Grille logarithmique de 25 points (index 12 = moyenne géométrique), exclusion des points non-`ok` (infeasible si `< 3` points valides), raffinement `scipy.optimize.minimize_scalar(..., method="bounded")` autour du meilleur point, et évaluation explicite de la frontière $P_{\text{sat}}(T_{\text{int,out}})$ pour `two_stage_intercooler` (`at_feasibility_boundary`). |
| `sweeps/__init__.py` | Façade du sous-package | Exporte `DEFAULT_COMPLEXITY_ORDER`, `Constraints`, `Variant`, `apply_constraints`, `best_per_family`, `compute_breakeven`, `default_variants`, `run_sweep`, `select_best`, `smallest_feasible_limits`, `to_map`. |
| `sweeps/variants.py` | Générateur de variantes de balayage | `Variant`, `default_variants(...)` construisant l'ensemble standard (simple, flash $N=2..5$, intercooler $N=2..4$, ejector_expansion, steam_jet pour chaque `t_gen_C`, ejector_boost pour chaque `(t_gen_C, exponent)`). Toutes les efficacités sont des arguments nommés obligatoires (`*`). |
| `sweeps/sweep.py` | Exécution des balayages (utilise `pandas`) | `Constraints` (4 bornes max : `max_discharge_temperature_K`, `max_tip_mach`, `max_n_wheels_continuous`, `max_compressor_suction_volume_m3_per_s_per_kW`), `run_sweep(...)` sans contrainte sur la grille `(T_evap, T_cond)` avec `T0_K = T_cond_K - condenser_pinch_K`, court-circuit à `infeasible` si `T_cond_K <= T_evap_K + 1 K`, évaluation multi-scénarios et calcul `free_cooling_possible`. |
| `sweeps/selection.py` | Sélection, parcimonie, sensibilité et break-even | `apply_constraints`, `select_best` (parcimonie lexicographique sur `DEFAULT_COMPLEXITY_ORDER = ("has_heat_input", "n_ejectors", "n_compression_stages")` dans une tolérance relative `parsimony_tol`), `best_per_family`, `compute_breakeven` (calculant `pe_heat_breakeven` et `wins_with_free_heat` contraint et non-contraint par rapport au meilleur électrique), `smallest_feasible_limits`. |
| `sweeps/maps.py` | Conversion vers matrices JSON | `to_map(df_best, provenance, value_unit)` produisant les matrices 2D (`T_evap_C` x `T_cond_C`), `units` et `provenance` selon `docs/maps_schema.md`, en convertissant les `NaN` en `None`. |

---

### 4.3 Couche API HTTP FastAPI `backend/api/` (21 fichiers `.py`)

| Fichier | Rôle principal | Symboles clés |
|---|---|---|
| `api/__init__.py` | Exports publics de la couche API | Réexporte `ILLUSTRATIVE_V1`, `PRESETS`, `build_topology_spec`, `criteria_to_json`, `graph_to_json`, `result_to_json`, `topology_to_json`. |
| `api/app.py` | Fabrique d'application FastAPI | `API_PREFIX = "/api/v1"`, `LOCALHOST_ORIGIN_REGEX`, `create_app(settings=None)`. Monte les 4 routeurs, le CORS (localhost/127.0.0.1 uniquement ; les origines `*.e2b.app` seulement si `R718_API_CORS_ALLOW_E2B_APP` est activée), les gestionnaires d'erreurs et `JsonLogMiddleware`, et initialise `app.state.settings` et `app.state.service`. |
| `api/settings.py` | Configuration runtime | `REPO_ROOT`, `Settings` (dataclass : `request_timeout_s = 10.0`, `cache_size = 256`, `max_compare_items = 8`, `max_n_stages = 20`, `max_saturation_points = 500`, `maps_dir = REPO_ROOT / "output" / "maps"`, `cors_allow_e2b_app = False` via `R718_API_CORS_ALLOW_E2B_APP`), méthode `from_env()` lisant `R718_API_*` et `R718_MAPS_DIR`. |
| `api/errors.py` | Enveloppe d'erreurs HTTP uniforme | `ApiError(Exception)`, `error_body(code, message, field)`, `install_error_handlers(app)` gérant `ApiError`, `RequestValidationError` (422 `validation_error`), `StarletteHTTPException` (404 `not_found` ou `http_error`) et `Exception` (500 `internal_error`). |
| `api/logging_mw.py` | Journalisation JSON structurée | `LOGGER_NAME = "r718.api"`, `JsonLogMiddleware(BaseHTTPMiddleware)`, `install_logging(app)`. Émet une ligne JSON par requête (avec `topology_id`, `result_status`, `cache` injectés via `request.state.log_fields` sans écraser les champs réservés). |
| `api/runtime.py` | Exécution hors boucle événementielle + timeout | `run_with_timeout(func, timeout_s)` via `starlette.concurrency.run_in_threadpool` et `asyncio.wait_for`, levant `ApiError(504, "timeout", ...)`. |
| `api/schemas.py` | 15 modèles de domaine Pydantic v2 (contrat v1.0) | `CONTRACT_VERSION = "1.0"`, `unit_field` (`json_schema_extra={"unit": ...}`), `FiniteNumber`, `_Model(BaseModel)`, `ConditionsIn`, `ParameterSpecOut`, `DynamicParameterSpecOut`, `TopologySpecOut`, `StatePointOut`, `FlowsOut` (`extra="allow"` pour `W_comp_k_W`, `Q_int_k_W`), `ResultOut` (alias `COP`), `CriteriaResultOut`, `PositionOut`, `NodeType`, `NodeOut`, `EdgeOut`, `GraphOut`, `IllustrativeValue`, `PresetCriteriaOut`, `PresetOut`. |
| `api/schemas_http.py` | 18 modèles d'enveloppes HTTP Pydantic v2 | `_Model(BaseModel)`, `ErrorDetail`, `ErrorResponse`, `HealthOut`, `TopologyListOut`, `PresetListOut`, `GraphRequest`, `CriteriaParamsIn`, `PresetRef`, `SimulateRequest`, `CriteriaProvenanceOut`, `SimulateResponse`, `CompareItemIn`, `CompareRequest`, `CompareItemOut`, `CompareResponse`, `SaturationOut`, `MapEntryOut`, `MapIndexOut`. |
| `api/units.py` | Table canonique des unités du contrat v1.0 | `ALLOWED_UNITS` (15 unités), `UNIT_BY_SUFFIX`, `FLOW_UNIT = "W"`, `FLOW_KEY_PATTERN`, `CRITERIA_UNITS` (20 clés), `DIAGNOSTIC_UNITS` (23 clés). |
| `api/topology.py` | Construction de `TopologySpecOut` depuis `TOPOLOGIES` | `FAMILY_BY_TOPOLOGY`, `_PARAM_META`, `_OPTIONAL_PARAMS`, `_CASCADE_TOPOLOGIES`, `build_topology_spec`. Note : ajoute automatiquement `" TODO: verify source"` à la description si `illustrative` est vrai et la chaîne absente (lignes 60–61). |
| `api/presets.py` | Presets nommés illustratifs (API uniquement) | `ILLUSTRATIVE_V1` (`id="illustrative_v1"`, `illustrative=True`, `T0_rule="T_cond - condenser_pinch"`, `condenser_pinch_K=10.0`, `work_coefficient=0.5`, `tip_speed_m_per_s=350.0`, `primary_energy_per_electric=2.5`, scénarios `waste=0.0` et `boiler=1.11`, efficacités `eta_is=0.7`, `eta_nozzle=0.9`, `eta_mix=0.95`, `eta_diffuser=0.9`, `eta_pump=0.7`) et `PRESETS`. |
| `api/criteria_inputs.py` | Résolution `criteria_params` vs `preset` | `resolve_criteria(conditions, criteria_params, preset)` : rejette si les deux sont fournis (422), résout `T0_K = T_cond_K - condenser_pinch_K` pour un preset, retourne `(CriteriaParams, CriteriaProvenanceOut)`. |
| `api/validation.py` | Validation des paramètres à la frontière HTTP | `validate_params(topology_id, params, max_n_stages)` : vérifie topologie (404), clés statiques ou dynamiques `P_int_[1-9][0-9]*_Pa` (422 `unknown_parameter`), types finis, entiers (`n_stages`), bornes min/max/`max_n_stages` (422 `out_of_bounds`), et requis (422 `missing_parameter`). |
| `api/serialization.py` | Sérialisation pure vers contrat v1.0 | `BRANCH_ROLES`, `result_to_json`, `criteria_to_json`, `graph_to_json`, `topology_to_json`. Dérive les débits par point d'état (`null` aux points de branchement `cond_outlet` de `steam_jet_single` et `ejector_boost`) et par arête (`total = motive + suction`), convertit tout non-fini en `None`. |
| `api/service.py` | Orchestration + cache LRU thread-safe | `SimulationBundle`, `SimulationService` (`OrderedDict` + `threading.Lock`, stats `hits`/`misses`, exécute `TOPOLOGIES[id].run`, `graph_for`, `evaluate_criteria`, puis sérialise). |
| `api/water.py` | Courbe de saturation de l'eau | `saturation_curve(T_min_K, T_max_K, n, max_points, backend=None)` via `PropertyBackend` uniquement (retourne `SaturationOut` entre `T_triple_K` et `T_critical_K`). |
| `api/maps_store.py` | Lecture seule des cartes JSON précalculées | `list_maps(maps_dir)` (exclut `index.json`, tolère répertoire absent) et `load_map(maps_dir, name)` (protégé contre traversée de chemin via `_NAME_RE`). |
| `api/routes_meta.py` | Routes métadonnées (`tags=["meta"]`) | `GET /health`, `GET /topologies`, `GET /topologies/{topology_id}`, `GET /presets`. |
| `api/routes_simulate.py` | Routes calcul (`tags=["simulation"]`) | `POST /graph`, `POST /simulate` (ajoute header `X-Cache: hit|miss`), `POST /compare` (max `settings.max_compare_items = 8`, sans classement). |
| `api/routes_water.py` | Route eau (`tags=["water"]`) | `GET /water/saturation?T_min_K&T_max_K&n`. |
| `api/routes_maps.py` | Routes cartes (`tags=["maps"]`) | `GET /maps`, `GET /maps/{name}`. |

---

### 4.4 Scripts d'exemples `backend/examples/` (9 fichiers `.py`)

| Script | Étape couverte | Rôle |
|---|---|---|
| `backend/examples/step1_reference.py` | Étape 1 | Affiche le cas de référence `simple_stage` à `5/45 °C, 1 kW` pour `eta_is` $\in \{0{,}7, 1{,}0\}$ et la table des 4 points d'état. |
| `backend/examples/step2_comparison.py` | Étapes 2a–2b | Compare `simple_stage`, `two_stage_flash_tank` ($P_{\text{int}}$ géométrique) et `two_stage_intercooler` ($T_{\text{int,out}} \in \{28{,}5, 40, 60, 80\}\ ^\circ\text{C}$, $T_{\text{sink}} = 35\ ^\circ\text{C}$). |
| `backend/examples/step2c_optimum.py` | Étape 2c | Exécute `optimize_P_int` pour `two_stage_flash_tank` et `two_stage_intercooler` ($\eta_{\text{is}} \in \{0{,}6, 0{,}7, 0{,}8, 0{,}9\}$) et calcule la bande de platitude à $\pm 1\ \%$ via un scan à 200 points. |
| `backend/examples/step2d_nstage.py` | Étape 2d | Compare les cascades `n_stage_flash_cascade` et `n_stage_intercooler` pour $N = 1..5$ à rapports de pression égaux. |
| `backend/examples/step3a_steam_jet.py` | Étape 3a | Évalue `steam_jet_single` pour $T_{\text{gen}} \in \{100, 120, 140, 160\}\ ^\circ\text{C}$ et $T_{\text{cond}} \in \{35, 45\}\ ^\circ\text{C}$. |
| `backend/examples/step3b_ejector_expansion.py` | Étape 3b | Compare `ejector_expansion` à `simple_stage` à `(5, 45)` °C et `(15, 35)` °C (vérifie le faible gain attendu). |
| `backend/examples/step3c_ejector_boost.py` | Étape 3c | Évalue `ejector_boost` sur $T_{\text{gen}} \in \{100, 120, 140, 160\}\ ^\circ\text{C}$ et exposants $P_{\text{mid}} \in \{1/3, 1/2, 2/3\}$ vs `simple_stage`. |
| `backend/examples/step4a_criteria.py` | Étape 4a | Évalue les 20 critères (`evaluate_criteria`) sur les topologies électriques, thermiques et hybrides sous les scénarios illustratifs `waste` et `boiler`. |
| `backend/examples/step4b_selection_map.py` | Étape 4b/4c | Lance un balayage complet (ou `--quick`), écrit `output/step4b_sweep.csv` et les 16 cartes dans `output/maps/`, et affiche matrices gagnants, meilleur par famille, sensibilité aux contraintes et table `break-even`. |

---

### 4.5 Suite de tests & jeux de référence `backend/tests/` (28 `.py` + 22 `.json` = 50 fichiers)

#### Modules de tests Python (28 fichiers)

| Module de test | Périmètre vérifié |
|---|---|
| `backend/tests/conftest.py` | Fixtures partagées : `contract_fixture_params()`, `contract_conditions` (`5/45 °C, 1 kW`), `contract_params`, `api_client` (avec `maps_dir` temporaire), `SIMPLE_REQUEST`. |
| `backend/tests/test_props.py` | Qualités saturées (`0.0`/`1.0`) vs monophasiques (`None`), allers-retours `PT`/`PH`, erreur domaine sous le point triple, `NaN`, vitesse du son (`sound_speed`) en vapeur saturée/frontière `PT`/liquide, `triple_point_temperature` et `critical_temperature`. |
| `backend/tests/test_roots.py` | Tests unitaires de `cycles/_roots.py` (`find_log_roots`) sur résidus synthétiques (0/1/2 racines, exclusion des zones `None`, zéro exact). |
| `backend/tests/test_ejector.py` | Modèle HEM `ejector_point` (bilan enthalpique, quantité de mouvement, monotonie $P_{\text{out}}(w)$, limite $w=0$, infaisabilité si $h_{\text{mix}} < h_f$), absence de Mach, et `ejector_sections` (maximum intérieur au col, linéarité en débit). |
| `backend/tests/test_simple_stage.py` | Pressions/qualités de référence, bilans à `1e-6`, détente isenthalpique, COP < Carnot, $\eta_{\text{is}}=1$, cas `infeasible`/`out_of_domain`, `TypeError`/`ValueError`, registre `TOPOLOGIES`. |
| `backend/tests/test_two_stage_flash.py` | Numérotation `1..8`, bilans masse/énergie du ballon et du cycle (`1e-6`), détentes isenthalpiques, bornes de $P_{\text{int}}$, paramètres manquants, point triple. |
| `backend/tests/test_two_stage_intercooler.py` | Numérotation `1..6`, bilan incluant `Q_int`, isobaricité, limites $T_{\text{sat}}(P_{\text{int}})$ et $T_2$ (devoir nul), `SINK_WARNING` si $T_{\text{int,out}} < T_{\text{sink}}$. |
| `backend/tests/test_n_stage_flash.py` | Équivalence $N=1 \equiv$ `simple_stage` et $N=2 \equiv$ `two_stage_flash_tank` à `1e-9`, bilans télescopiques $N=2..5$, séquence des rôles à $N=3$, erreurs sur `n_stages` et surcharges `P_int_*`. |
| `backend/tests/test_n_stage_intercooler.py` | Équivalence $N=1 \equiv$ `simple_stage` (sans intercooler), $N=2 \equiv$ `two_stage_intercooler`, bilans $N=2..5$, `T_int_out_K` ignoré à $N=1$, `SINK_WARNING`, validations. |
| `backend/tests/test_steam_jet.py` | Structure `1..8`, `cop_basis="thermal"`, bilan énergétique à `1e-6`, cohérence $P_{\text{out}}(w) = P_{\text{cond}}$, diagnostics éjecteur, surchauffe motrice, `NO_ROOT_REASON`. |
| `backend/tests/test_ejector_expansion.py` | Structure `1..9`, `FLASHING_WARNING`, bilan énergétique, fermeture séparateur $x_{\text{sep}} = 1/(1+w)$, états saturés à $P_d$, diagnostics, cas infaisable documenté (`T_cond=100 C, eta_is=0.05`). |
| `backend/tests/test_ejector_boost.py` | Structure `1..9`, `cop_basis="hybrid"`, `HYBRID_COP_WARNING`, bilan incluant $W_{\text{comp}} + W_{\text{pump}}$, $P_{\text{out}} = P_{\text{mid}}$, détection compression humide (`WET_REASON`), bornes $P_{\text{mid}}$/$P_{\text{gen}}$. |
| `backend/tests/test_stage_fields.py` | Contrat des champs par étage (`stage_suction_volume_flows_m3_per_s`, `stage_intercooler_duties_W`) sur les 8 topologies et équivalences $N=2$ et $N=1$ sans intercooler. |
| `backend/tests/test_intermediate_pressure.py` | Validation de `optimize_P_int` vs balayage force brute 200 pts, cas où la moyenne géométrique est infaisable et l'optimum se trouve sur la frontière $P_{\text{sat}}(T_{\text{int,out}})$, `< 3` points valides, cycle non supporté. |
| `backend/tests/test_criteria.py` | Valeurs calculées à la main (5/45 °C), invariant exergétique électrique, débit vapeur évaporateur sur les 8 cycles, couverture complète de `TOPOLOGY_STAGE_MAP`, `carnot_ratio=None` en hybride, absence de `pandas`/`scipy` dans `criteria/`. |
| `backend/tests/test_sweeps.py` | Grille `run_sweep`, court-circuit `T_cond <= T_evap + 1 K`, logique free-cooling, déterminisme, contraintes (`apply_constraints`, `select_best`), parcimonie, `compute_breakeven`, `smallest_feasible_limits`, `to_map`, confinement `pandas` à `sweeps/`. |
| `backend/tests/test_build_maps.py` | Exécution de `scripts/build_maps.py --quick`, vérification des 16 cartes + `index.json`, absence de `NaN`, provenance complète, relecture via `api.maps_store.list_maps`. |
| `backend/tests/test_golden.py` | Comparaison à `1e-6` relatif contre les 3 fichiers de `backend/tests/golden/`. |
| `backend/tests/test_golden_api.py` | Comparaison à `1e-6` relatif contre les 8 bundles de `backend/tests/golden_api/`. |
| `backend/tests/test_contract_graphs.py` | Invariants des graphes (`GRAPH_BUILDERS == TOPOLOGIES`, unicité IDs, rôles internes vs arêtes, utilitaires, paramètres éditables, **conservation de la masse à `1e-9`** à chaque nœud réfrigérant pour toutes topologies et $N=1..5$, comptages `EXPECTED_COUNTS`). |
| `backend/tests/test_contract_serialization.py` | Sérialisation sans `NaN`, `BRANCH_ROLES`, bilan énergétique des `flows` à `1e-6`, `TopologySpecOut`, `PRESETS`, présence de chaque champ Pydantic dans `docs/contract.md`, confinement des imports (`pydantic`/`fastapi`/`starlette`/`pandas`/`scipy`). |
| `backend/tests/test_contract_units.py` | Cohérence exacte des chaînes d'unités entre `docs/contract.md`, `schemas.py` (`json_schema_extra["unit"]`), `api/units.py`, suffixes de noms, et clés réellement émises par `criteria` et les 8 cycles. |
| `backend/tests/test_api_app.py` | Tests FastAPI `TestClient` : `/health`, `/topologies`, `/presets`, `/graph`, `/simulate` (et cache `X-Cache`), `/compare` (max 8, sans classement), statuts physiques en HTTP 200, enveloppes d'erreur 4xx, CORS localhost uniquement, timeout 504, logs JSON, `/maps` vide. |
| `backend/tests/test_api_golden.py` | Rejoue les 10 cas de `scripts/make_golden_http.py` contre `backend/tests/golden_http/*.json` + snapshot strict de `/api/v1/openapi.json` et vérification des métadonnées d'unités OpenAPI. |
| `backend/tests/test_api_logging.py` | Tests unitaires de `JsonLogMiddleware` (200 sans query string, fusion `log_fields` sans collision, exception 500, 404). |
| `backend/tests/test_api_maps.py` | Tests `GET /api/v1/maps` et `GET /api/v1/maps/{name}` (indexation, exclusion `index.json`, JSON corrompu ignoré, protection `../` contre traversée de chemin, répertoire absent). |
| `backend/tests/test_api_validation.py` | Tests unitaires de `validate_params` (conversions float, suppression `None`, 404 topologie, 422 paramètres inconnus/manquants/hors bornes/fractionnaires/non-finis/bool, clés dynamiques `P_int_{k}_Pa`). |
| `backend/tests/test_api_water.py` | Tests `GET /api/v1/water/saturation` et `saturation_curve` (monotonie, valeurs de vapeur saturée, erreurs 422 sur bornes triple/critique/`n`). |

#### Jeux de référence JSON golden (22 fichiers)

- **`backend/tests/golden/` (3 fichiers)** — générés par `scripts/make_golden.py` :
  - `simple_stage_5C_45C_1kW_eta0p7.json`
  - `ejector_expansion_5C_45C_1kW_eta0p7.json`
  - `ejector_boost_5C_45C_1kW_eta0p7.json`
- **`backend/tests/golden_api/` (8 fichiers)** — générés par `scripts/make_golden_api.py` (un bundle `{contract_version, topology, graph, result}` par topologie) :
  - `simple_stage.json`, `two_stage_flash_tank.json`, `two_stage_intercooler.json`, `n_stage_flash_cascade.json`, `n_stage_intercooler.json`, `steam_jet_single.json`, `ejector_expansion.json`, `ejector_boost.json`
- **`backend/tests/golden_http/` (11 fichiers)** — générés par `scripts/make_golden_http.py` :
  - `compare_three.json`, `error_out_of_bounds.json`, `error_unknown_topology.json`, `graph_flash_n3.json`, `openapi.json`, `presets.json`, `simulate_ejector_boost_preset.json`, `simulate_infeasible.json`, `simulate_simple_stage_preset.json`, `topologies.json`, `water_saturation.json`

---

## 5. Graphes détaillés du backend

### 5.1 Graphe des dépendances inter-fichiers / inter-modules

#### 5.1.1 Diagramme Mermaid — Cœur physique `r718_cycles/`

> **Mécanismes notables visibles dans le graphe** :
> 1. `r718_cycles/__init__.py` utilise un dictionnaire `_LAZY` + `__getattr__` (`importlib.import_module`) vers `types.py` et `cycles/__init__.py` pour éviter tout import circulaire à l'importation du package.
> 2. `components/ejector.py` réexporte `EjectorSections` et `ejector_sections` depuis `components/ejector_sections.py` en fin de fichier (ligne 303), tandis que `components/ejector_sections.py` importe `EjectorPoint` depuis `components/ejector.py` uniquement sous `if TYPE_CHECKING:` (lien de typage statique sans boucle à l'exécution).

```mermaid
flowchart TB
  subgraph EXT["Dépendances externes isolées"]
    COOL["CoolProp.CoolProp"]
    SCIPY["scipy.optimize"]
    PANDAS["pandas"]
  end

  subgraph CORE_ROOT["r718_cycles/ (racine)"]
    PKG["__init__.py (_LAZY)"]
    TYPES["types.py"]
    PROPS["props.py"]
    GRAPHS["graphs.py"]
  end

  subgraph COMP["r718_cycles/components/"]
    COMP_INIT["components/__init__.py"]
    COMP_C["components/compressor.py"]
    COMP_E["components/ejector.py"]
    COMP_ES["components/ejector_sections.py"]
  end

  subgraph CYC["r718_cycles/cycles/"]
    CYC_INIT["cycles/__init__.py (TOPOLOGIES)"]
    ROOTS["cycles/_roots.py"]
    COMMON["cycles/common.py"]
    C_SIM["cycles/simple_stage.py"]
    C_2F["cycles/two_stage_flash.py"]
    C_2I["cycles/two_stage_intercooler.py"]
    C_NF["cycles/n_stage_flash.py"]
    C_NI["cycles/n_stage_intercooler.py"]
    C_SJ["cycles/steam_jet.py"]
    C_EE["cycles/ejector_expansion.py"]
    C_EB["cycles/ejector_boost.py"]
  end

  subgraph CRIT["r718_cycles/criteria/"]
    CRIT_INIT["criteria/__init__.py"]
    CRIT_CORE["criteria/core.py"]
    CRIT_SM["criteria/stage_map.py"]
  end

  subgraph OPT["r718_cycles/optimization/"]
    OPT_INIT["optimization/__init__.py"]
    OPT_P["optimization/intermediate_pressure.py"]
  end

  subgraph SWP["r718_cycles/sweeps/"]
    SWP_INIT["sweeps/__init__.py"]
    SWP_VAR["sweeps/variants.py"]
    SWP_RUN["sweeps/sweep.py"]
    SWP_SEL["sweeps/selection.py"]
    SWP_MAP["sweeps/maps.py"]
  end

  PKG -.->|"lazy _LAZY"| TYPES
  PKG -.->|"lazy _LAZY"| CYC_INIT
  PROPS --> COOL

  COMP_INIT --> COMP_C
  COMP_INIT --> COMP_E
  COMP_C --> PROPS
  COMP_E --> PROPS
  COMP_E --> TYPES
  COMP_E -->|"re-export L303"| COMP_ES
  COMP_ES --> PROPS
  COMP_ES --> TYPES
  COMP_ES -.->|"TYPE_CHECKING"| COMP_E

  COMMON --> PROPS
  COMMON --> TYPES
  C_SIM --> COMP_C
  C_SIM --> PROPS
  C_SIM --> TYPES
  C_2F --> COMP_C
  C_2F --> COMMON
  C_2F --> PROPS
  C_2F --> TYPES
  C_2I --> COMP_C
  C_2I --> COMMON
  C_2I --> PROPS
  C_2I --> TYPES
  C_NF --> COMP_C
  C_NF --> COMMON
  C_NF --> PROPS
  C_NF --> TYPES
  C_NI --> COMP_C
  C_NI --> COMMON
  C_NI --> C_2I
  C_NI --> PROPS
  C_NI --> TYPES
  C_SJ --> COMP_E
  C_SJ --> COMMON
  C_SJ --> PROPS
  C_SJ --> TYPES
  C_EE --> COMP_C
  C_EE --> COMP_E
  C_EE --> ROOTS
  C_EE --> COMMON
  C_EE --> PROPS
  C_EE --> TYPES
  C_EB --> COMP_C
  C_EB --> COMP_E
  C_EB --> ROOTS
  C_EB --> COMMON
  C_EB --> C_2I
  C_EB --> PROPS
  C_EB --> TYPES

  CYC_INIT --> TYPES
  CYC_INIT --> C_SIM
  CYC_INIT --> C_2F
  CYC_INIT --> C_2I
  CYC_INIT --> C_NF
  CYC_INIT --> C_NI
  CYC_INIT --> C_SJ
  CYC_INIT --> C_EE
  CYC_INIT --> C_EB

  CRIT_INIT --> CRIT_CORE
  CRIT_INIT --> CRIT_SM
  CRIT_SM --> TYPES
  CRIT_CORE --> CRIT_SM
  CRIT_CORE --> PROPS
  CRIT_CORE --> TYPES

  OPT_INIT --> OPT_P
  OPT_P --> SCIPY
  OPT_P --> CYC_INIT
  OPT_P --> COMMON
  OPT_P --> PROPS
  OPT_P --> TYPES

  SWP_INIT --> SWP_VAR
  SWP_INIT --> SWP_RUN
  SWP_INIT --> SWP_SEL
  SWP_INIT --> SWP_MAP
  SWP_VAR --> PROPS
  SWP_MAP --> PANDAS
  SWP_SEL --> PANDAS
  SWP_SEL --> CRIT_INIT
  SWP_SEL --> CRIT_SM
  SWP_SEL --> SWP_RUN
  SWP_RUN --> PANDAS
  SWP_RUN --> CRIT_INIT
  SWP_RUN --> CRIT_SM
  SWP_RUN --> CYC_INIT
  SWP_RUN --> COMMON
  SWP_RUN --> PROPS
  SWP_RUN --> SWP_VAR
  SWP_RUN --> TYPES
```

#### 5.1.2 Diagramme Mermaid — Couche HTTP `api/` et ses liens vers `r718_cycles/`

```mermaid
flowchart LR
  subgraph WEB["Frameworks HTTP & Validation"]
    FASTAPI["fastapi"]
    STAR["starlette"]
    PYD["pydantic"]
  end

  subgraph CORE["r718_cycles/ (cible)"]
    C_PKG["r718_cycles"]
    C_TYPES["types.py"]
    C_PROPS["props.py"]
    C_GRAPHS["graphs.py"]
    C_CYC["cycles/__init__.py"]
    C_CRIT["criteria/__init__.py"]
    C_CRIT_C["criteria/core.py"]
    C_CRIT_SM["criteria/stage_map.py"]
  end

  subgraph API["backend/api/"]
    A_INIT["api/__init__.py"]
    A_APP["api/app.py"]
    A_SET["api/settings.py"]
    A_ERR["api/errors.py"]
    A_LOG["api/logging_mw.py"]
    A_RUN["api/runtime.py"]
    A_SCH["api/schemas.py"]
    A_SCHH["api/schemas_http.py"]
    A_UNIT["api/units.py"]
    A_TOPO["api/topology.py"]
    A_PRE["api/presets.py"]
    A_CRITIN["api/criteria_inputs.py"]
    A_VAL["api/validation.py"]
    A_SER["api/serialization.py"]
    A_SVC["api/service.py"]
    A_WAT["api/water.py"]
    A_MAPS["api/maps_store.py"]
    A_RMETA["api/routes_meta.py"]
    A_RSIM["api/routes_simulate.py"]
    A_RWAT["api/routes_water.py"]
    A_RMAP["api/routes_maps.py"]
  end

  A_SCH --> PYD
  A_SCHH --> PYD
  A_SCHH --> A_SCH
  A_ERR --> FASTAPI
  A_ERR --> STAR
  A_LOG --> FASTAPI
  A_LOG --> STAR
  A_RUN --> STAR
  A_RUN --> A_ERR

  A_PRE --> A_SCH
  A_TOPO --> A_SCH
  A_TOPO --> C_CYC
  A_TOPO --> C_TYPES

  A_SER --> A_SCH
  A_SER --> A_TOPO
  A_SER --> C_CRIT_C
  A_SER --> C_CRIT_SM
  A_SER --> C_GRAPHS
  A_SER --> C_TYPES

  A_CRITIN --> A_ERR
  A_CRITIN --> A_PRE
  A_CRITIN --> A_SCHH
  A_CRITIN --> C_CRIT
  A_CRITIN --> C_TYPES

  A_VAL --> A_ERR
  A_VAL --> A_TOPO
  A_VAL --> C_CYC

  A_SVC --> A_ERR
  A_SVC --> A_SCH
  A_SVC --> A_SER
  A_SVC --> C_CRIT
  A_SVC --> C_CYC
  A_SVC --> C_GRAPHS
  A_SVC --> C_TYPES

  A_WAT --> A_ERR
  A_WAT --> A_SCHH
  A_WAT --> C_PROPS

  A_MAPS --> A_ERR
  A_MAPS --> A_SCHH

  A_RMETA --> FASTAPI
  A_RMETA --> C_PKG
  A_RMETA --> C_CYC
  A_RMETA --> A_ERR
  A_RMETA --> A_PRE
  A_RMETA --> A_SCH
  A_RMETA --> A_SCHH
  A_RMETA --> A_SET
  A_RMETA --> A_TOPO

  A_RSIM --> FASTAPI
  A_RSIM --> C_GRAPHS
  A_RSIM --> C_TYPES
  A_RSIM --> A_CRITIN
  A_RSIM --> A_ERR
  A_RSIM --> A_RUN
  A_RSIM --> A_SCH
  A_RSIM --> A_SCHH
  A_RSIM --> A_SER
  A_RSIM --> A_SVC
  A_RSIM --> A_SET
  A_RSIM --> A_VAL

  A_RWAT --> FASTAPI
  A_RWAT --> A_RUN
  A_RWAT --> A_SCHH
  A_RWAT --> A_WAT

  A_RMAP --> FASTAPI
  A_RMAP --> A_MAPS
  A_RMAP --> A_SCHH

  A_APP --> FASTAPI
  A_APP --> A_ERR
  A_APP --> A_LOG
  A_APP --> A_RMAP
  A_APP --> A_RMETA
  A_APP --> A_RSIM
  A_APP --> A_RWAT
  A_APP --> A_SCHH
  A_APP --> A_SVC
  A_APP --> A_SET

  A_INIT --> A_PRE
  A_INIT --> A_SER
  A_INIT --> A_TOPO
```

#### 5.1.3 Diagramme Mermaid — Consommateurs externes (`examples/`, `scripts/`, `tests/`)

```mermaid
flowchart LR
  subgraph SCRIPTS["scripts/ (racine dépôt)"]
    S_MG["scripts/make_golden.py"]
    S_MGA["scripts/make_golden_api.py"]
    S_MGH["scripts/make_golden_http.py"]
    S_BM["scripts/build_maps.py"]
  end

  subgraph EX["backend/examples/"]
    E1["step1_reference.py"]
    E2["step2_comparison.py"]
    E2C["step2c_optimum.py"]
    E2D["step2d_nstage.py"]
    E3A["step3a_steam_jet.py"]
    E3B["step3b_ejector_expansion.py"]
    E3C["step3c_ejector_boost.py"]
    E4A["step4a_criteria.py"]
    E4B["step4b_selection_map.py"]
  end

  subgraph TESTS["backend/tests/ (28 fichiers .py)"]
    T_CONF["conftest.py"]
    T_PHYS["test_props, test_roots, test_ejector, test_simple_stage, test_two_stage_*, test_n_stage_*, test_steam_jet, test_ejector_*, test_stage_fields, test_intermediate_pressure, test_criteria, test_sweeps, test_golden"]
    T_CONT["test_contract_graphs, test_contract_serialization, test_contract_units, test_golden_api"]
    T_API["test_api_app, test_api_golden, test_api_logging, test_api_maps, test_api_validation, test_api_water, test_build_maps"]
  end

  subgraph TARGETS["Cibles backend"]
    CORE["r718_cycles/*"]
    API["api/*"]
    PD["pandas"]
    FAST["fastapi.testclient / pytest"]
  end

  S_MG --> CORE
  S_MGA --> CORE
  S_MGA --> API
  S_MGA --> T_CONF
  S_MGH --> API
  S_MGH --> FAST
  S_BM --> CORE

  E1 --> CORE
  E2 --> CORE
  E2C --> CORE
  E2D --> CORE
  E3A --> CORE
  E3B --> CORE
  E3C --> CORE
  E4A --> CORE
  E4B --> CORE
  E4B --> PD

  T_CONF --> CORE
  T_CONF --> API
  T_CONF --> FAST
  T_PHYS --> CORE
  T_PHYS --> PD
  T_CONT --> CORE
  T_CONT --> API
  T_API --> API
  T_API --> CORE
  T_API --> S_MGH
  T_API --> S_BM
```

#### 5.1.4 Tableaux d'adjacence exhaustifs (source -> cibles exactes importées)

##### A. `backend/r718_cycles/` (29 fichiers)

| Source | Cibles internes importées (`r718_cycles.*`) | Dépendances tierces / stdlib structurantes |
|---|---|---|
| `r718_cycles/__init__.py` | *Dynamique via `_LAZY` (`importlib`)* : `r718_cycles.types` (`Conditions`, `Result`, `StatePoint`), `r718_cycles.cycles` (`TOPOLOGIES`) | `importlib`, `typing` |
| `r718_cycles/types.py` | *(aucune)* | `math`, `numbers`, `dataclasses`, `typing` |
| `r718_cycles/props.py` | *(aucune)* | **`CoolProp.CoolProp`**, `math`, `dataclasses`, `functools`, `typing` |
| `r718_cycles/graphs.py` | *(aucune)* | `collections.abc`, `dataclasses` |
| `r718_cycles/components/__init__.py` | `r718_cycles.components.compressor`, `r718_cycles.components.ejector` | *(aucune)* |
| `r718_cycles/components/compressor.py` | `r718_cycles.props` (`FluidState`, `PropertyBackend`) | `math` |
| `r718_cycles/components/ejector.py` | `r718_cycles.props` (`FluidState`, `PropertyBackend`, `PropertyDomainError`), `r718_cycles.types` (`Status`), `r718_cycles.components.ejector_sections` (`EjectorSections`, `ejector_sections`, ligne 303) | `math`, `numbers`, `dataclasses`, `functools` |
| `r718_cycles/components/ejector_sections.py` | `r718_cycles.props` (`PropertyBackend`, `PropertyDomainError`), `r718_cycles.types` (`Status`), `r718_cycles.components.ejector` (`EjectorPoint` sous `TYPE_CHECKING` uniquement) | `math`, `numbers`, `dataclasses`, `typing` |
| `r718_cycles/cycles/__init__.py` | `r718_cycles.types`, `r718_cycles.cycles.simple_stage`, `r718_cycles.cycles.two_stage_flash`, `r718_cycles.cycles.two_stage_intercooler`, `r718_cycles.cycles.n_stage_flash`, `r718_cycles.cycles.n_stage_intercooler`, `r718_cycles.cycles.steam_jet`, `r718_cycles.cycles.ejector_expansion`, `r718_cycles.cycles.ejector_boost` | `collections.abc`, `dataclasses` |
| `r718_cycles/cycles/_roots.py` | *(aucune)* | `math`, `collections.abc`, `dataclasses` |
| `r718_cycles/cycles/common.py` | `r718_cycles.props` (`FluidState`), `r718_cycles.types` (`Conditions`, `Result`, `StatePoint`, `Status`) | `math`, `numbers`, `collections.abc` |
| `r718_cycles/cycles/simple_stage.py` | `r718_cycles.components.compressor`, `r718_cycles.props`, `r718_cycles.types` | `math`, `numbers`, `collections.abc` |
| `r718_cycles/cycles/two_stage_flash.py` | `r718_cycles.components.compressor`, `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | `collections.abc` |
| `r718_cycles/cycles/two_stage_intercooler.py` | `r718_cycles.components.compressor`, `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | `collections.abc` |
| `r718_cycles/cycles/n_stage_flash.py` | `r718_cycles.components.compressor`, `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | `collections.abc` |
| `r718_cycles/cycles/n_stage_intercooler.py` | `r718_cycles.components.compressor`, `r718_cycles.cycles.common`, `r718_cycles.cycles.two_stage_intercooler` (`SATURATION_TOL_K`, `SINK_WARNING`, `ZERO_DUTY_TOL_K`), `r718_cycles.props`, `r718_cycles.types` | `collections.abc` |
| `r718_cycles/cycles/steam_jet.py` | `r718_cycles.components.ejector`, `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | `math`, `collections.abc` |
| `r718_cycles/cycles/ejector_expansion.py` | `r718_cycles.components.compressor`, `r718_cycles.components.ejector`, `r718_cycles.cycles._roots`, `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | `math`, `collections.abc`, `dataclasses` |
| `r718_cycles/cycles/ejector_boost.py` | `r718_cycles.components.compressor`, `r718_cycles.components.ejector`, `r718_cycles.cycles._roots`, `r718_cycles.cycles.common`, `r718_cycles.cycles.two_stage_intercooler` (`SATURATION_TOL_K`), `r718_cycles.props`, `r718_cycles.types` | `math`, `collections.abc`, `dataclasses` |
| `r718_cycles/criteria/__init__.py` | `r718_cycles.criteria.core`, `r718_cycles.criteria.stage_map` | *(aucune)* |
| `r718_cycles/criteria/core.py` | `r718_cycles.criteria.stage_map`, `r718_cycles.props`, `r718_cycles.types` | `math`, `numbers`, `dataclasses` |
| `r718_cycles/criteria/stage_map.py` | `r718_cycles.types` | `re`, `dataclasses`, `typing` |
| `r718_cycles/optimization/__init__.py` | `r718_cycles.optimization.intermediate_pressure` | *(aucune)* |
| `r718_cycles/optimization/intermediate_pressure.py` | `r718_cycles.cycles` (`TOPOLOGIES`), `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.types` | **`scipy.optimize` (`minimize_scalar`)**, `math`, `numbers`, `collections`, `collections.abc`, `dataclasses` |
| `r718_cycles/sweeps/__init__.py` | `r718_cycles.sweeps.maps`, `r718_cycles.sweeps.selection`, `r718_cycles.sweeps.sweep`, `r718_cycles.sweeps.variants` | *(aucune)* |
| `r718_cycles/sweeps/variants.py` | `r718_cycles.props` | `collections.abc`, `dataclasses` |
| `r718_cycles/sweeps/sweep.py` | `r718_cycles.criteria`, `r718_cycles.criteria.stage_map`, `r718_cycles.cycles` (`TOPOLOGIES`), `r718_cycles.cycles.common`, `r718_cycles.props`, `r718_cycles.sweeps.variants`, `r718_cycles.types` | **`pandas`**, `json`, `math`, `numbers`, `time`, `collections.abc`, `dataclasses` |
| `r718_cycles/sweeps/selection.py` | `r718_cycles.criteria`, `r718_cycles.criteria.stage_map`, `r718_cycles.sweeps.sweep` | **`pandas`**, `math`, `collections.abc` |
| `r718_cycles/sweeps/maps.py` | *(aucune)* | **`pandas`**, `math`, `collections.abc` |

##### B. `backend/api/` (21 fichiers)

| Source | Cibles `r718_cycles.*` | Cibles `api.*` | Dépendances tierces / stdlib |
|---|---|---|---|
| `api/__init__.py` | *(aucune)* | `api.presets`, `api.serialization`, `api.topology` | *(aucune)* |
| `api/app.py` | *(aucune)* | `api.errors`, `api.logging_mw`, `api.routes_maps`, `api.routes_meta`, `api.routes_simulate`, `api.routes_water`, `api.schemas_http`, `api.service`, `api.settings` | `fastapi` (`FastAPI`, `CORSMiddleware`) |
| `api/criteria_inputs.py` | `r718_cycles.criteria`, `r718_cycles.types` | `api.errors`, `api.presets`, `api.schemas_http` | *(aucune)* |
| `api/errors.py` | *(aucune)* | *(aucune)* | `fastapi`, `starlette.exceptions`, `logging` |
| `api/logging_mw.py` | *(aucune)* | *(aucune)* | `fastapi`, `starlette.middleware.base`, `starlette.responses`, `json`, `logging`, `time` |
| `api/maps_store.py` | *(aucune)* | `api.errors`, `api.schemas_http` | `json`, `re`, `pathlib`, `typing` |
| `api/presets.py` | *(aucune)* | `api.schemas` | *(aucune)* |
| `api/routes_maps.py` | *(aucune)* | `api.maps_store`, `api.schemas_http` | `fastapi`, `typing` |
| `api/routes_meta.py` | `r718_cycles`, `r718_cycles.cycles` | `api.errors`, `api.presets`, `api.schemas`, `api.schemas_http`, `api.settings`, `api.topology` | `fastapi`, `subprocess`, `functools`, `importlib.metadata` |
| `api/routes_simulate.py` | `r718_cycles.graphs`, `r718_cycles.types` | `api.criteria_inputs`, `api.errors`, `api.runtime`, `api.schemas`, `api.schemas_http`, `api.serialization`, `api.service`, `api.settings`, `api.validation` | `fastapi` |
| `api/routes_water.py` | *(aucune)* | `api.runtime`, `api.schemas_http`, `api.water` | `fastapi` |
| `api/runtime.py` | *(aucune)* | `api.errors` | `asyncio`, `starlette.concurrency`, `collections.abc`, `typing` |
| `api/schemas.py` | *(aucune)* | *(aucune)* | `pydantic`, `typing` |
| `api/schemas_http.py` | *(aucune)* | `api.schemas` | `pydantic`, `typing` |
| `api/serialization.py` | `r718_cycles.criteria.core`, `r718_cycles.criteria.stage_map`, `r718_cycles.graphs`, `r718_cycles.types` | `api.schemas`, `api.topology` | `math`, `re`, `collections.abc` |
| `api/service.py` | `r718_cycles.criteria`, `r718_cycles.cycles`, `r718_cycles.graphs`, `r718_cycles.types` | `api.errors`, `api.schemas`, `api.serialization` | `json`, `collections`, `dataclasses`, `threading` |
| `api/settings.py` | *(aucune)* | *(aucune)* | `os`, `dataclasses`, `pathlib` |
| `api/topology.py` | `r718_cycles.cycles`, `r718_cycles.types` | `api.schemas` | *(aucune)* |
| `api/units.py` | *(aucune)* | *(aucune)* | `*(aucune — module de constantes pures)*` |
| `api/validation.py` | `r718_cycles.cycles` | `api.errors`, `api.topology` | `math`, `re`, `collections.abc` |
| `api/water.py` | `r718_cycles.props` | `api.errors`, `api.schemas_http` | *(aucune)* |

##### C. `backend/examples/` (9 fichiers), `scripts/` (4 fichiers) et `backend/tests/` (28 fichiers `.py`)

| Source | Cibles importées (`r718_cycles.*`, `api.*`, externes) |
|---|---|
| `examples/step1_reference.py` | `r718_cycles.cycles.simple_stage`, `r718_cycles.types` |
| `examples/step2_comparison.py` | `r718_cycles.cycles`, `r718_cycles.props`, `r718_cycles.types`, `math` |
| `examples/step2c_optimum.py` | `r718_cycles.cycles`, `r718_cycles.optimization`, `r718_cycles.props`, `r718_cycles.types`, `math` |
| `examples/step2d_nstage.py` | `r718_cycles.cycles`, `r718_cycles.types` |
| `examples/step3a_steam_jet.py` | `r718_cycles.cycles.steam_jet`, `r718_cycles.types` |
| `examples/step3b_ejector_expansion.py` | `r718_cycles.cycles.ejector_expansion`, `r718_cycles.cycles.simple_stage`, `r718_cycles.types` |
| `examples/step3c_ejector_boost.py` | `r718_cycles.cycles.ejector_boost`, `r718_cycles.cycles.simple_stage`, `r718_cycles.props`, `r718_cycles.types`, `math` |
| `examples/step4a_criteria.py` | `r718_cycles.criteria`, `r718_cycles.cycles.{ejector_boost,ejector_expansion,n_stage_flash,n_stage_intercooler,simple_stage,steam_jet}`, `r718_cycles.props`, `r718_cycles.types` |
| `examples/step4b_selection_map.py` | `pandas`, `r718_cycles.components.ejector`, `r718_cycles.criteria`, `r718_cycles.sweeps`, `r718_cycles.sweeps.variants`, `argparse`, `importlib.util`, `json`, `pathlib` |
| `scripts/make_golden.py` | `r718_cycles.cycles`, `r718_cycles.types`, `dataclasses`, `json`, `pathlib`, `sys` |
| `scripts/make_golden_api.py` | `api.serialization`, `api.topology`, `conftest` (`backend/tests/conftest.py`), `r718_cycles.cycles`, `r718_cycles.graphs`, `r718_cycles.types` |
| `scripts/make_golden_http.py` | `fastapi.testclient`, `api.app`, `api.settings` |
| `scripts/build_maps.py` | `r718_cycles` (`__version__`), `r718_cycles.criteria`, `r718_cycles.sweeps` (pas d'import direct de `pandas` : reçoit un DataFrame de `run_sweep`) |
| `tests/conftest.py` | `pytest`, `r718_cycles.props`, `r718_cycles.types`, `fastapi.testclient`, `api.app`, `api.settings` |
| `tests/test_props.py` | `pytest`, `r718_cycles.props` |
| `tests/test_roots.py` | `pytest`, `r718_cycles.cycles._roots` |
| `tests/test_ejector.py` | `pytest`, `r718_cycles.components.ejector`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_simple_stage.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.simple_stage`, `r718_cycles.types` |
| `tests/test_two_stage_flash.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.two_stage_flash`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_two_stage_intercooler.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.two_stage_intercooler`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_n_stage_flash.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.{n_stage_flash,simple_stage,two_stage_flash}`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_n_stage_intercooler.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.{n_stage_intercooler,simple_stage,two_stage_intercooler}`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_steam_jet.py` | `pytest`, `r718_cycles.components.ejector`, `r718_cycles.cycles`, `r718_cycles.cycles.steam_jet`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_ejector_expansion.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.cycles.ejector_expansion`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_ejector_boost.py` | `pytest`, `r718_cycles.components.ejector`, `r718_cycles.cycles`, `r718_cycles.cycles.ejector_boost`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_stage_fields.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.types` |
| `tests/test_intermediate_pressure.py` | `pytest`, `r718_cycles.cycles`, `r718_cycles.optimization`, `r718_cycles.optimization.intermediate_pressure`, `r718_cycles.props`, `r718_cycles.types` |
| `tests/test_criteria.py` | `pytest`, `r718_cycles.cycles`, tous les 8 modules de `r718_cycles.cycles.*`, `r718_cycles.criteria`, `r718_cycles.types`, `r718_cycles.props` |
| `tests/test_sweeps.py` | `pytest`, `pandas`, `r718_cycles.criteria`, `r718_cycles.cycles.simple_stage`, `r718_cycles.sweeps`, `r718_cycles.types` |
| `tests/test_build_maps.py` | `api.maps_store`, charge `scripts/build_maps.py` via `importlib.util` |
| `tests/test_golden.py` | `pytest`, `r718_cycles.cycles.{ejector_boost,ejector_expansion,simple_stage}`, `r718_cycles.types` |
| `tests/test_golden_api.py` | `pytest`, `api.serialization`, `api.topology`, `r718_cycles.cycles`, `r718_cycles.graphs`, `r718_cycles.types` |
| `tests/test_contract_graphs.py` | `pytest`, `api.schemas`, `api.serialization`, `api.topology`, `r718_cycles.cycles`, `r718_cycles.graphs`, `r718_cycles.types` |
| `tests/test_contract_serialization.py` | `pytest`, `pydantic`, `api.schemas`, `api.presets`, `api.serialization`, `api.topology`, `r718_cycles.criteria`, `r718_cycles.cycles`, `r718_cycles.types` |
| `tests/test_contract_units.py` | `pytest`, `pydantic`, `api.schemas`, `api.serialization`, `api.units`, `r718_cycles.criteria`, `r718_cycles.cycles`, `r718_cycles.types` |
| `tests/test_api_app.py` | `pytest`, `fastapi.testclient`, `api.app`, `api.settings`, `conftest`, `r718_cycles.cycles`, `r718_cycles.types` |
| `tests/test_api_golden.py` | `pytest`, `fastapi.testclient`, charge `scripts/make_golden_http.py` via `importlib.util` |
| `tests/test_api_logging.py` | `fastapi`, `fastapi.testclient`, `api.logging_mw` |
| `tests/test_api_maps.py` | `pytest`, `fastapi`, `fastapi.testclient`, `api.errors`, `api.maps_store`, `api.routes_maps`, `api.settings` |
| `tests/test_api_validation.py` | `pytest`, `api.errors`, `api.validation`, `r718_cycles.cycles` |
| `tests/test_api_water.py` | `pytest`, `fastapi`, `fastapi.testclient`, `api.errors`, `api.routes_water`, `api.settings`, `api.water`, `r718_cycles.props` |

---

### 5.2 Graphe des relations entre classes

#### 5.2.1 `classDiagram` Mermaid — Classes du cœur physique (`r718_cycles/`)

```mermaid
classDiagram
  direction TB

  class ValueError
  class Protocol
  class PropertyDomainError {
    +str inputs
    +__init__(message, inputs)
  }
  class FluidState {
    <<frozen dataclass>>
    +float T_K
    +float P_Pa
    +float h_J_per_kg
    +float s_J_per_kgK
    +float rho_kg_per_m3
    +float|None x
  }
  class PropertyBackend {
    <<Protocol>>
    +state(k1, v1, k2, v2) FluidState
    +h(k1, v1, k2, v2) float
    +s(k1, v1, k2, v2) float
    +p(k1, v1, k2, v2) float
    +T(k1, v1, k2, v2) float
    +rho(k1, v1, k2, v2) float
    +quality(k1, v1, k2, v2) float|None
    +saturation_pressure(T_K) float
    +saturation_temperature(P_Pa) float
    +sound_speed(k1, v1, k2, v2) float
    +triple_point_temperature() float
    +critical_temperature() float
  }
  class CoolPropBackend {
    -_eval(output, k1, v1, k2, v2) float
    +state(...) FluidState
    +sound_speed(...) float
  }
  ValueError <|-- PropertyDomainError
  Protocol <|.. PropertyBackend
  PropertyBackend <|.. CoolPropBackend : implements
  CoolPropBackend ..> FluidState : creates
  CoolPropBackend ..> PropertyDomainError : raises

  class Conditions {
    <<frozen dataclass>>
    +float T_evap_K
    +float T_cond_K
    +float Q_evap_W
    +float|None T_source_K
    +__post_init__()
    +from_celsius(...) Conditions
  }
  class StatePoint {
    <<frozen dataclass>>
    +int id
    +str label
    +float T_K
    +float P_Pa
    +float h_J_per_kg
    +float s_J_per_kgK
    +float rho_kg_per_m3
    +float|None x
    +str role
  }
  class Result {
    <<frozen dataclass>>
    +str topology_id
    +Status status
    +str|None reason
    +float|None cop
    +float|None electric_power_W
    +float|None thermal_input_power_W
    +float|None mass_flow_kg_per_s
    +float|None condenser_duty_W
    +float|None suction_volume_flow_m3_per_s
    +float|None pressure_ratio
    +float|None discharge_temperature_K
    +tuple~StatePoint~ state_points
    +dict~str,float|None~ parameters_used
    +tuple~str~ warnings
    +tuple~float~ stage_pressure_ratios
    +tuple~float~ stage_discharge_temperatures_K
    +float|None intercooler_duty_W
    +dict~str,float~ mass_flows_kg_per_s
    +tuple~float~ stage_suction_volume_flows_m3_per_s
    +tuple~float~ stage_intercooler_duties_W
    +Literal cop_basis
    +dict~str,float~ diagnostics
    +COP() float|None
  }
  class ParameterSpec {
    <<frozen dataclass>>
    +str name
    +str unit
    +float|None minimum
    +float|None maximum
    +str description
    +float|None default
  }
  Result *-- "0..*" StatePoint : state_points

  class CycleSpec {
    <<frozen dataclass>>
    +str topology_id
    +str label
    +str description
    +CycleFn run
    +tuple~ParameterSpec~ parameters
  }
  CycleSpec *-- "1..*" ParameterSpec : parameters
  CycleSpec ..> Conditions : run takes
  CycleSpec ..> Result : run returns

  class GraphNode {
    <<frozen dataclass>>
    +str id
    +str type
    +str label
    +int|None stage
    +tuple~str~ editable_params
    +tuple~int,int~ position
  }
  class GraphEdge {
    <<frozen dataclass>>
    +str id
    +str source
    +str target
    +str kind
    +str label
    +str|None state_role
    +str|None flow_key
    +str|None mass_flow_key
  }
  class Graph {
    <<frozen dataclass>>
    +str topology_id
    +dict~str,float~ params_echo
    +tuple~GraphNode~ nodes
    +tuple~GraphEdge~ edges
  }
  class _Builder {
    +str topology_id
    +dict~str,float~ params
    +list~GraphNode~ nodes
    +list~GraphEdge~ edges
    +node(...) str
    +edge(...)
    +refr(...)
    +utilities(...)
    +power(...)
    +build() Graph
  }
  Graph *-- "0..*" GraphNode : nodes
  Graph *-- "0..*" GraphEdge : edges
  _Builder ..> Graph : builds
  _Builder o-- GraphNode
  _Builder o-- GraphEdge

  class EjectorPoint {
    <<frozen dataclass>>
    +Status status
    +str|None reason
    +tuple~str~ warnings
    +FluidState|None nozzle_exit_state
    +FluidState|None mixed_state
    +FluidState|None outlet_state
    +float|None P_out_Pa
    +int diffuser_root_iterations
  }
  class EjectorSections {
    <<frozen dataclass>>
    +Status status
    +str|None reason
    +tuple~str~ warnings
    +float|None throat_area_m2
    +float|None nozzle_exit_area_m2
    +float|None mixing_area_m2
    +float|None nozzle_exit_to_throat_ratio
    +float|None mixing_to_throat_ratio
    +float|None G_max_kg_per_m2s
    +float|None P_throat_Pa
    +float|None m_motive_kg_per_s
  }
  EjectorPoint o-- "0..3" FluidState
  EjectorSections ..> EjectorPoint : sized from

  class RootScanResult {
    <<frozen dataclass>>
    +tuple~float~ roots
    +int n_valid
    +int n_scan
    +int total_iterations
  }
  class CandidateExp["ejector_expansion._Candidate"] {
    <<dataclass>>
    +float w
    +EjectorPoint point
    +FluidState sep_vapor
    +FluidState sep_liquid
    +float x_sep
    +FluidState comp_discharge
    +float cop
  }
  class CandidateBoost["ejector_boost._Candidate"] {
    <<dataclass>>
    +float w
    +FluidState point_outlet
    +FluidState comp_discharge
    +float cop_electric
  }
  CandidateExp *-- EjectorPoint
  CandidateExp o-- FluidState
  CandidateBoost o-- FluidState

  class CriteriaParams {
    <<frozen dataclass>>
    +float T0_K
    +float primary_energy_per_electric
    +float primary_energy_per_heat
    +float tip_speed_m_per_s
    +float work_coefficient
    +float|None heat_source_temperature_K
    +__post_init__()
  }
  class CriteriaResult {
    <<frozen dataclass>>
    +dict~str,float|None~ values
    +dict~str,str~ reasons
    +tuple~str~ warnings
    +str cop_basis
  }
  class StageSpec {
    <<frozen dataclass>>
    +str inlet_role
    +str discharge_role
    +str|None flow_key
  }
  class TopologyStages {
    <<frozen dataclass>>
    +Literal kind
    +tuple~StageSpec~ stages
    +str|None reason
  }
  TopologyStages *-- "0..*" StageSpec : stages

  class IntermediatePressureOptimum {
    <<frozen dataclass>>
    +str topology_id
    +Status status
    +str|None reason
    +float|None P_int_optimum_Pa
    +float|None cop_optimum
    +float|None cop_geometric_mean
    +float|None relative_gain_vs_geometric_mean
    +int n_evaluations
    +bool converged
    +Result|None result
    +float|None P_evap_Pa
    +float|None P_cond_Pa
    +bool at_feasibility_boundary
  }
  IntermediatePressureOptimum o-- "0..1" Result : result

  class Constraints {
    <<frozen dataclass>>
    +float|None max_discharge_temperature_K
    +float|None max_tip_mach
    +float|None max_n_wheels_continuous
    +float|None max_compressor_suction_volume_m3_per_s_per_kW
    +__post_init__()
  }
  class Variant {
    <<frozen dataclass>>
    +str name
    +str topology_id
    +Callable params_builder
    +float|None t_gen_K
    +float|None p_mid_exponent
    +int|None n_stages
  }
```

#### 5.2.2 `classDiagram` Mermaid — Classes de la couche HTTP (`api/`)

```mermaid
classDiagram
  direction TB

  class Exception
  class BaseHTTPMiddleware
  class BaseModel

  class ApiError {
    +int status_code
    +str code
    +str message
    +str|None field
    +__init__(status_code, code, message, field)
  }
  class JsonLogMiddleware {
    +dispatch(request, call_next) Response
  }
  class Settings {
    <<frozen dataclass>>
    +float request_timeout_s
    +int cache_size
    +int max_compare_items
    +int max_n_stages
    +int max_saturation_points
    +Path maps_dir
    +from_env() Settings
  }
  class SimulationBundle {
    <<frozen dataclass>>
    +ResultOut result
    +CriteriaResultOut|None criteria
    +GraphOut graph
  }
  class SimulationService {
    -int _cache_size
    -OrderedDict _cache
    -Lock _lock
    +int hits
    +int misses
    +__init__(cache_size)
    -_key(topology_id, conditions, params, criteria) str
    +simulate(topology_id, conditions, params, criteria) tuple
    -_compute(topology_id, conditions, params, criteria) SimulationBundle
  }
  Exception <|-- ApiError
  BaseHTTPMiddleware <|-- JsonLogMiddleware
  SimulationService o-- SimulationBundle : caches
  SimulationBundle *-- ResultOut
  SimulationBundle o-- CriteriaResultOut
  SimulationBundle *-- GraphOut

  class DomainModel["schemas._Model"] {
    +ConfigDict model_config
  }
  class HttpModel["schemas_http._Model"] {
    +ConfigDict model_config
  }
  BaseModel <|-- DomainModel
  BaseModel <|-- HttpModel

  class ConditionsIn {
    +T_evap_K
    +T_cond_K
    +Q_evap_W
    +T_source_K
  }
  class ParameterSpecOut {
    +name
    +label
    +unit
    +kind
    +required
    +default
    +min
    +max
    +description
    +illustrative
    +source
    +group
  }
  class DynamicParameterSpecOut {
    +pattern
    +index_from
    +index_to_expr
    +unit
    +description
    +optional
  }
  class TopologySpecOut {
    +contract_version
    +id
    +label
    +description
    +family
    +parameters
    +dynamic_parameters
    +conditions_used
  }
  class StatePointOut {
    +index
    +role
    +label
    +T_K
    +P_Pa
    +h_J_per_kg
    +s_J_per_kgK
    +rho_kg_per_m3
    +x
    +mass_flow_kg_per_s
  }
  class FlowsOut {
    +Q_evap_W
    +Q_cond_W
    +Q_gen_W
    +W_comp_W
    +W_pump_W
    +Q_int_W
  }
  class ResultOut {
    +contract_version
    +topology_id
    +status
    +reason
    +warnings
    +cop_basis
    +COP
    +electric_power_W
    +thermal_input_W
    +mass_flows_kg_per_s
    +state_points
    +stage_pressure_ratios
    +stage_discharge_temperatures_K
    +stage_suction_volume_flows_m3_per_s
    +stage_intercooler_duties_W
    +intercooler_duty_W
    +suction_volume_flow_m3_per_s
    +pressure_ratio
    +discharge_temperature_K
    +diagnostics
    +parameters
    +flows
  }
  class CriteriaResultOut {
    +contract_version
    +values
    +reasons
    +warnings
    +cop_basis
  }
  class PositionOut {
    +x
    +y
  }
  class NodeOut {
    +id
    +type
    +label
    +stage
    +editable_params
    +position
  }
  class EdgeOut {
    +id
    +source
    +target
    +kind
    +state_role
    +flow_key
    +mass_flow_kg_per_s
    +label
  }
  class GraphOut {
    +contract_version
    +topology_id
    +params_echo
    +nodes
    +edges
  }
  class IllustrativeValue {
    +value
    +illustrative
    +source
  }
  class PresetCriteriaOut {
    +T0_rule
    +condenser_pinch_K
    +work_coefficient
    +tip_speed_m_per_s
    +primary_energy_per_electric
    +primary_energy_per_heat_scenarios
  }
  class PresetOut {
    +contract_version
    +id
    +illustrative
    +criteria_params
    +efficiencies
  }

  DomainModel <|-- ConditionsIn
  DomainModel <|-- ParameterSpecOut
  DomainModel <|-- DynamicParameterSpecOut
  DomainModel <|-- TopologySpecOut
  DomainModel <|-- StatePointOut
  DomainModel <|-- FlowsOut
  DomainModel <|-- ResultOut
  DomainModel <|-- CriteriaResultOut
  DomainModel <|-- PositionOut
  DomainModel <|-- NodeOut
  DomainModel <|-- EdgeOut
  DomainModel <|-- GraphOut
  DomainModel <|-- IllustrativeValue
  DomainModel <|-- PresetCriteriaOut
  DomainModel <|-- PresetOut

  TopologySpecOut *-- "0..*" ParameterSpecOut
  TopologySpecOut *-- "0..*" DynamicParameterSpecOut
  ResultOut *-- "0..*" StatePointOut
  ResultOut *-- FlowsOut
  NodeOut *-- PositionOut
  GraphOut *-- "0..*" NodeOut
  GraphOut *-- "0..*" EdgeOut
  PresetCriteriaOut *-- IllustrativeValue
  PresetOut *-- PresetCriteriaOut
  PresetOut *-- IllustrativeValue

  class ErrorDetail {
    +code
    +message
    +field
  }
  class ErrorResponse {
    +error
  }
  class HealthOut {
    +contract_version
    +status
    +api_version
    +package_version
    +coolprop_version
    +git_commit
  }
  class TopologyListOut {
    +contract_version
    +topologies
  }
  class PresetListOut {
    +contract_version
    +presets
  }
  class GraphRequest {
    +topology_id
    +params
  }
  class CriteriaParamsIn {
    +T0_K
    +primary_energy_per_electric
    +primary_energy_per_heat
    +tip_speed_m_per_s
    +work_coefficient
    +heat_source_temperature_K
  }
  class PresetRef {
    +preset_id
    +scenario
  }
  class SimulateRequest {
    +topology_id
    +conditions
    +params
    +criteria_params
    +preset
  }
  class CriteriaProvenanceOut {
    +preset_id
    +scenario
    +illustrative
    +T0_K
  }
  class SimulateResponse {
    +contract_version
    +result
    +criteria
    +graph
    +criteria_provenance
  }
  class CompareItemIn {
    +label
    +topology_id
    +params
  }
  class CompareRequest {
    +conditions
    +items
    +criteria_params
    +preset
  }
  class CompareItemOut {
    +label
    +topology_id
    +result
    +criteria
  }
  class CompareResponse {
    +contract_version
    +items
    +criteria_provenance
  }
  class SaturationOut {
    +contract_version
    +T_triple_K
    +T_critical_K
    +T_K
    +P_Pa
    +hf_J_per_kg
    +hg_J_per_kg
    +sf_J_per_kgK
    +sg_J_per_kgK
    +vf_m3_per_kg
    +vg_m3_per_kg
  }
  class MapEntryOut {
    +name
    +criterion
    +scenario
    +constraint_set
    +parsimonious
    +illustrative
  }
  class MapIndexOut {
    +contract_version
    +maps_dir_exists
    +maps
  }

  HttpModel <|-- ErrorDetail
  HttpModel <|-- ErrorResponse
  HttpModel <|-- HealthOut
  HttpModel <|-- TopologyListOut
  HttpModel <|-- PresetListOut
  HttpModel <|-- GraphRequest
  HttpModel <|-- CriteriaParamsIn
  HttpModel <|-- PresetRef
  HttpModel <|-- SimulateRequest
  HttpModel <|-- CriteriaProvenanceOut
  HttpModel <|-- SimulateResponse
  HttpModel <|-- CompareItemIn
  HttpModel <|-- CompareRequest
  HttpModel <|-- CompareItemOut
  HttpModel <|-- CompareResponse
  HttpModel <|-- SaturationOut
  HttpModel <|-- MapEntryOut
  HttpModel <|-- MapIndexOut

  ErrorResponse *-- ErrorDetail
  TopologyListOut *-- TopologySpecOut
  PresetListOut *-- PresetOut
  SimulateRequest *-- ConditionsIn
  SimulateRequest o-- CriteriaParamsIn
  SimulateRequest o-- PresetRef
  SimulateResponse *-- ResultOut
  SimulateResponse o-- CriteriaResultOut
  SimulateResponse *-- GraphOut
  SimulateResponse o-- CriteriaProvenanceOut
  CompareRequest *-- ConditionsIn
  CompareRequest *-- CompareItemIn
  CompareRequest o-- CriteriaParamsIn
  CompareRequest o-- PresetRef
  CompareItemOut *-- ResultOut
  CompareItemOut o-- CriteriaResultOut
  CompareResponse *-- CompareItemOut
  CompareResponse o-- CriteriaProvenanceOut
  MapIndexOut *-- MapEntryOut
```

#### 5.2.3 Fiches détaillées de toutes les classes réelles (`r718_cycles/` & `api/`)

##### A. Classes de `r718_cycles/` (25 classes logiques / 26 définitions AST)

| Classe & Module | Nature / Héritage | Attributs / Champs clés | Méthodes & Rôle |
|---|---|---|---|
| `PropertyDomainError` (`props.py`) | `Exception` (`ValueError`) | `inputs: str` | `__init__(message, inputs="")` — Erreur métier de domaine thermodynamique. |
| `FluidState` (`props.py`) | `@dataclass(frozen=True)` | `T_K`, `P_Pa`, `h_J_per_kg`, `s_J_per_kgK`, `rho_kg_per_m3`, `x` | État complet d'un point eau/vapeur (`x=None` en monophasique). |
| `PropertyBackend` (`props.py`) | `typing.Protocol` | — | 12 méthodes : `state`, `h`, `s`, `p`, `T`, `rho`, `quality`, `saturation_pressure`, `saturation_temperature`, `sound_speed`, `triple_point_temperature`, `critical_temperature`. |
| `CoolPropBackend` (`props.py`) | Implémente `PropertyBackend` | — | `_eval` + les 12 méthodes du protocole (déléguant à `_props_si_cached` et `cp.AbstractState("HEOS", "Water")`). |
| `Conditions` (`types.py`) | `@dataclass(frozen=True)` | `T_evap_K`, `T_cond_K`, `Q_evap_W`, `T_source_K` | `__post_init__` (valide nombres réels finis), `from_celsius(...)` (constructeur alternatif). |
| `StatePoint` (`types.py`) | `@dataclass(frozen=True)` | `id`, `label`, `T_K`, `P_Pa`, `h_J_per_kg`, `s_J_per_kgK`, `rho_kg_per_m3`, `x`, `role` | Un point d'état numéroté dans un `Result`. |
| `Result` (`types.py`) | `@dataclass(frozen=True)` | `topology_id`, `status`, `reason`, `cop`, `electric_power_W`, `thermal_input_power_W`, `mass_flow_kg_per_s`, `condenser_duty_W`, `suction_volume_flow_m3_per_s`, `pressure_ratio`, `discharge_temperature_K`, `state_points`, `parameters_used`, `warnings`, `stage_pressure_ratios`, `stage_discharge_temperatures_K`, `intercooler_duty_W`, `mass_flows_kg_per_s`, `stage_suction_volume_flows_m3_per_s`, `stage_intercooler_duties_W`, `cop_basis`, `diagnostics` | Propriété `COP` (alias de `cop`). Structure uniforme de sortie pour toutes les topologies. |
| `ParameterSpec` (`types.py`) | `@dataclass(frozen=True)` | `name`, `unit`, `minimum`, `maximum`, `description`, `default` | Métadonnées d'un paramètre utilisateur d'un cycle. |
| `GraphNode` (`graphs.py`) | `@dataclass(frozen=True)` | `id`, `type`, `label`, `stage`, `editable_params`, `position` | Nœud d'un graphe de circuit. |
| `GraphEdge` (`graphs.py`) | `@dataclass(frozen=True)` | `id`, `source`, `target`, `kind`, `label`, `state_role`, `flow_key`, `mass_flow_key` | Arête (`refrigerant`, `heat`, `work`). |
| `Graph` (`graphs.py`) | `@dataclass(frozen=True)` | `topology_id`, `params_echo`, `nodes`, `edges` | Description complète d'un graphe de circuit. |
| `_Builder` (`graphs.py`) | Classe utilitaire interne | `topology_id`, `params`, `nodes`, `edges` | `__init__`, `node`, `edge`, `refr`, `utilities`, `power`, `build` -> `Graph`. |
| `EjectorPoint` (`components/ejector.py`) | `@dataclass(frozen=True)` | `status`, `reason`, `warnings`, `h_motive_J_per_kg`, `P_motive_Pa`, `s_motive_J_per_kgK`, `h_suction_J_per_kg`, `P_suction_Pa`, `w`, `nozzle_exit_state`, `mixed_state`, `outlet_state`, `u_motive_m_per_s`, `u_mix_m_per_s`, `x_nozzle_exit`, `h0_mix_J_per_kg`, `h_mix_J_per_kg`, `h_out_s_J_per_kg`, `s_mix_J_per_kgK`, `P_out_Pa`, `diffuser_root_iterations` | Point de fonctionnement 1D HEM de l'éjecteur. |
| `EjectorSections` (`components/ejector_sections.py` & `components/ejector.py`) | `@dataclass(frozen=True)` | `status`, `reason`, `warnings`, `throat_area_m2`, `nozzle_exit_area_m2`, `mixing_area_m2`, `nozzle_exit_to_throat_ratio`, `mixing_to_throat_ratio`, `G_max_kg_per_m2s`, `P_throat_Pa`, `m_motive_kg_per_s` | Sections géométriques calculées ; défini dans `ejector_sections.py` (et défini puis réexporté dans `ejector.py`). |
| `CycleSpec` (`cycles/__init__.py`) | `@dataclass(frozen=True)` | `topology_id`, `label`, `description`, `run`, `parameters` | Entrée du registre `TOPOLOGIES`. |
| `RootScanResult` (`cycles/_roots.py`) | `@dataclass(frozen=True)` | `roots`, `n_valid`, `n_scan`, `total_iterations` | Résultat de `find_log_roots`. |
| `_Candidate` (`cycles/ejector_expansion.py`) | `@dataclass` (interne) | `w`, `point`, `sep_vapor`, `sep_liquid`, `x_sep`, `comp_discharge`, `cop` | Candidat racine valide pour `ejector_expansion`. |
| `_Candidate` (`cycles/ejector_boost.py`) | `@dataclass` (interne) | `w`, `point_outlet`, `comp_discharge`, `cop_electric` | Candidat racine sec valide pour `ejector_boost`. |
| `CriteriaParams` (`criteria/core.py`) | `@dataclass(frozen=True)` | `T0_K`, `primary_energy_per_electric`, `primary_energy_per_heat`, `tip_speed_m_per_s`, `work_coefficient`, `heat_source_temperature_K` | `__post_init__` (validation stricte des bornes). |
| `CriteriaResult` (`criteria/core.py`) | `@dataclass(frozen=True)` | `values`, `reasons`, `warnings`, `cop_basis` | Dictionnaire des 20 critères et raisons pour les `None`. |
| `StageSpec` (`criteria/stage_map.py`) | `@dataclass(frozen=True)` | `inlet_role`, `discharge_role`, `flow_key` | Définition d'un étage de compression pour `evaluate_criteria`. |
| `TopologyStages` (`criteria/stage_map.py`) | `@dataclass(frozen=True)` | `kind`, `stages`, `reason` | Configuration d'étages d'une topologie (`fixed`, `n_flash`, `n_intercooler`, `none`). |
| `IntermediatePressureOptimum` (`optimization/intermediate_pressure.py`) | `@dataclass(frozen=True)` | `topology_id`, `status`, `reason`, `P_int_optimum_Pa`, `cop_optimum`, `cop_geometric_mean`, `relative_gain_vs_geometric_mean`, `n_evaluations`, `converged`, `result`, `P_evap_Pa`, `P_cond_Pa`, `at_feasibility_boundary` | Résultat de `optimize_P_int`. |
| `Constraints` (`sweeps/sweep.py`) | `@dataclass(frozen=True)` | `max_discharge_temperature_K`, `max_tip_mach`, `max_n_wheels_continuous`, `max_compressor_suction_volume_m3_per_s_per_kW` | `__post_init__` — Contraintes supérieures post-balayage. |
| `Variant` (`sweeps/variants.py`) | `@dataclass(frozen=True)` | `name`, `topology_id`, `params_builder`, `t_gen_K`, `p_mid_exponent`, `n_stages` | Variante nommée pour `run_sweep`. |

##### B. Classes de `backend/api/` (40 définitions AST : 5 applicatives + 2 `_Model` + 15 modèles domaine + 18 modèles HTTP)

| Module | Classes | Nature / Héritage | Rôle et attributs/méthodes principaux |
|---|---|---|---|
| `api/errors.py` | `ApiError` | `Exception` | Attributs `status_code`, `code`, `message`, `field` ; `__init__`. |
| `api/logging_mw.py` | `JsonLogMiddleware` | `BaseHTTPMiddleware` | Méthode `async dispatch(request, call_next) -> Response`. |
| `api/settings.py` | `Settings` | `@dataclass(frozen=True)` | `request_timeout_s`, `cache_size`, `max_compare_items`, `max_n_stages`, `max_saturation_points`, `maps_dir` ; méthode de classe `from_env()`. |
| `api/service.py` | `SimulationBundle`, `SimulationService` | `@dataclass(frozen=True)` / classe service | `SimulationBundle` (`result`, `criteria`, `graph`) ; `SimulationService` (`__init__`, `_key`, `simulate`, `_compute`, cache LRU protégé par `Lock`). |
| `api/schemas.py` | `_Model` + **15 modèles de domaine** : `ConditionsIn`, `ParameterSpecOut`, `DynamicParameterSpecOut`, `TopologySpecOut`, `StatePointOut`, `FlowsOut`, `ResultOut`, `CriteriaResultOut`, `PositionOut`, `NodeOut`, `EdgeOut`, `GraphOut`, `IllustrativeValue`, `PresetCriteriaOut`, `PresetOut` | `BaseModel` (`extra="ignore"`, sauf `FlowsOut` avec `extra="allow"`) | Implémentent tous les schémas du contrat v1.0 avec métadonnée d'unité `json_schema_extra["unit"]`. |
| `api/schemas_http.py` | `_Model` + **18 modèles HTTP** (détaillés ci-dessous) | `BaseModel` (`extra="ignore"`) | Enveloppes de requêtes/réponses des 10 routes `/api/v1/*` avec métadonnée d'unité sur chaque champ. |

**Détail des 18 modèles HTTP de `api/schemas_http.py` (héritant tous de `schemas_http._Model(BaseModel)`)** :

| Classe (`schemas_http.py`) | Attributs exacts (et unités SI / `-`) | Rôle HTTP |
|---|---|---|
| `ErrorDetail` | `code: str` (`-`), `message: str` (`-`), `field: str \| None` (`-`) | Détail d'une erreur requête/serveur. |
| `ErrorResponse` | `error: ErrorDetail` (`-`) | Enveloppe JSON de toutes les réponses 4xx / 5xx. |
| `HealthOut` | `contract_version: Literal["1.0"]` (`-`), `status: Literal["ok"]` (`-`), `api_version: str` (`-`), `package_version: str` (`-`), `coolprop_version: str` (`-`), `git_commit: str \| None` (`-`) | Réponse de `GET /api/v1/health`. |
| `TopologyListOut` | `contract_version: Literal["1.0"]` (`-`), `topologies: list[TopologySpecOut]` (`-`) | Réponse de `GET /api/v1/topologies`. |
| `PresetListOut` | `contract_version: Literal["1.0"]` (`-`), `presets: list[PresetOut]` (`-`) | Réponse de `GET /api/v1/presets`. |
| `GraphRequest` | `topology_id: str` (`-`), `params: dict[str, FiniteNumber \| None]` (`-`) | Corps de requête de `POST /api/v1/graph`. |
| `CriteriaParamsIn` | `T0_K: FiniteNumber` (`K`), `primary_energy_per_electric: FiniteNumber` (`1`), `primary_energy_per_heat: FiniteNumber` (`1`), `tip_speed_m_per_s: FiniteNumber` (`m/s`), `work_coefficient: FiniteNumber` (`1`), `heat_source_temperature_K: FiniteNumber \| None` (`K`) | Paramètres explicites de critères pour `/simulate` et `/compare`. |
| `PresetRef` | `preset_id: str` (`-`), `scenario: str` (`-`) | Référence à un preset nommé et un scénario thermique. |
| `SimulateRequest` | `topology_id: str` (`-`), `conditions: ConditionsIn` (`-`), `params: dict[str, FiniteNumber \| None]` (`-`), `criteria_params: CriteriaParamsIn \| None` (`-`), `preset: PresetRef \| None` (`-`) | Corps de requête de `POST /api/v1/simulate`. |
| `CriteriaProvenanceOut` | `preset_id: str \| None` (`-`), `scenario: str \| None` (`-`), `illustrative: bool \| None` (`-`), `T0_K: float` (`K`) | Provenance des critères évalués. |
| `SimulateResponse` | `contract_version: Literal["1.0"]` (`-`), `result: ResultOut` (`-`), `criteria: CriteriaResultOut \| None` (`-`), `graph: GraphOut` (`-`), `criteria_provenance: CriteriaProvenanceOut \| None` (`-`) | Réponse de `POST /api/v1/simulate`. |
| `CompareItemIn` | `label: str \| None` (`-`), `topology_id: str` (`-`), `params: dict[str, FiniteNumber \| None]` (`-`) | Un circuit candidat dans `CompareRequest`. |
| `CompareRequest` | `conditions: ConditionsIn` (`-`), `items: list[CompareItemIn]` (`-`), `criteria_params: CriteriaParamsIn \| None` (`-`), `preset: PresetRef \| None` (`-`) | Corps de requête de `POST /api/v1/compare`. |
| `CompareItemOut` | `label: str` (`-`), `topology_id: str` (`-`), `result: ResultOut` (`-`), `criteria: CriteriaResultOut \| None` (`-`) | Résultat par circuit dans `CompareResponse`. |
| `CompareResponse` | `contract_version: Literal["1.0"]` (`-`), `items: list[CompareItemOut]` (`-`), `criteria_provenance: CriteriaProvenanceOut \| None` (`-`) | Réponse de `POST /api/v1/compare` (non classée). |
| `SaturationOut` | `contract_version: Literal["1.0"]` (`-`), `T_triple_K: float` (`K`), `T_critical_K: float` (`K`), `T_K: list[float]` (`K`), `P_Pa: list[float]` (`Pa`), `hf_J_per_kg: list[float]` (`J/kg`), `hg_J_per_kg: list[float]` (`J/kg`), `sf_J_per_kgK: list[float]` (`J/(kg K)`), `sg_J_per_kgK: list[float]` (`J/(kg K)`), `vf_m3_per_kg: list[float]` (`m3/kg`), `vg_m3_per_kg: list[float]` (`m3/kg`) | Réponse de `GET /api/v1/water/saturation`. |
| `MapEntryOut` | `name: str` (`-`), `criterion: str \| None` (`-`), `scenario: str \| None` (`-`), `constraint_set: str \| None` (`-`), `parsimonious: bool` (`-`), `illustrative: bool \| None` (`-`) | Entrée d'index d'une carte précalculée. |
| `MapIndexOut` | `contract_version: Literal["1.0"]` (`-`), `maps_dir_exists: bool` (`-`), `maps: list[MapEntryOut]` (`-`) | Réponse de `GET /api/v1/maps`. |

---

## 6. Composants principaux du reste du dépôt

### 6.1 Frontend (`frontend/`)

- **Stack (`frontend/package.json`)** : `react 19.3.1`, `react-dom 19.3.1`, `@xyflow/react 13.1.0`, `zustand 5.1.0`, `typescript 5.9.3` (mode `strict` + `noUncheckedIndexedAccess` + `exactOptionalPropertyTypes` dans `tsconfig.json`), `vite 7.3.8`, `vitest 5.1.2`, `openapi-typescript 7.13.0`, `tsx 4.23.16`.
  - *Point d'écart notable* : bien que `AGENTS.md` et `docs/ROADMAP.md` (B1) mentionnent « Plotly or ECharts », aucune de ces deux bibliothèques n'est installée ; `PhDiagram.tsx` et `TsDiagram.tsx` dessinent les diagrammes thermodynamiques directement en `<svg>` React natif.
- **Contrat typé (`src/api/`)** :
  - `src/api/generated.ts` (1329 lignes) est généré par `npm run gen:types` depuis `backend/tests/golden_http/openapi.json`.
  - `src/api/client.ts` définit l'interface `CycleClient`, l'implémentation `ApiClient`, `ApiError` et `NetworkError`, en préservant les `AbortError` pour l'annulation des requêtes obsolètes.
- **Conversions d'unités (`src/units.ts`)** : unique module autorisé pour les conversions (`kelvinToCelsius`, `celsiusToKelvin`, `pascalToKilopascal`, `kilopascalToPascal`, `wattsToKilowatts`, `kilowattsToWatts`, `jPerKgToKjPerKg`, `kjPerKgToJPerKg`, `jPerKgKToKjPerKgK`).
- **État et persistance (`src/state/`)** :
  - `store.ts` (`createStore`, `useAppStore`) : gère `topologies`, `presetEfficiencies`, `selectedTopologyId`, `conditions` (en °C/kW), `params` (en unités d'affichage), `result`, `phase` (`idle|loading|ok|error`), `error`. Pré-remplit les rendements depuis le preset `illustrative_v1` et les valeurs de départ (`START_VALUES_SI`), applique un debounce de `300 ms`, annule les requêtes précédentes via `AbortController` et ignore toute réponse périmée (`localRequestId !== requestId`).
  - `config.ts` : `toConfigJson` / `fromConfigJson` pour importer/exporter les configurations en JSON (unités d'affichage).
- **Pages et composants (`src/App.tsx`, `src/main.tsx`, `src/styles.css`, `src/components/`)** :
  - `App.tsx` orchestre 3 onglets : **Simulator**, **Comparison**, **Selection maps**.
  - **Simulator** : `TopologySelector.tsx`, `ConditionsPanel.tsx` (sliders + champs numériques), `ParameterPanel.tsx` (badges `illustrative` et `*`), `NodeSidePanel.tsx` (paramètres éditables du nœud sélectionné), `GraphCanvas.tsx` (rendu React Flow strictement piloté par `response.graph`, étiquettes compactes/complètes au survol et clic), `StatusPanel.tsx` (respecte la règle #14 : aucun nombre si `status !== "ok"`), `PhDiagram.tsx` (échelle $\log_{10} P$ vs $h$) et `TsDiagram.tsx` ($T$ vs $s$).
  - **Comparison** (`ComparisonPage.tsx`) : sélection jusqu'à 8 topologies, appel `POST /compare` avec preset `illustrative_v1` / scénario `boiler`, tableau récapitulatif et barres COP groupées et normalisées **uniquement au sein de chaque `cop_basis`**.
  - **Selection maps** (`MapsPage.tsx`) : interroge `GET /maps` et `GET /maps/{name}`, affiche matrices (`winner`, `parsimonious_winner`, `margin`, `value`, `n_compression_stages`) sous forme de heatmap colorée, métadonnées de provenance, et bandeau permanent `ILLUSTRATIVE INPUTS — NOT LITERATURE VALUES` lorsque `provenance.illustrative === true`.
- **Tests frontend** : `src/units.test.ts` (6 tests) et `src/state/store.test.ts` (10 tests Vitest sur fake client & fake timers) ; `scripts/contract_smoke.ts` vérifie en conditions réelles les 8 topologies (dont $N=1..5$ pour les deux cascades), la cohérence `state_role` et l'absence de `NaN`/`Infinity`.

### 6.2 Scripts offline (`scripts/`)

| Script | Rôle | Sorties produites |
|---|---|---|
| `scripts/make_golden.py` | Génère les références physiques brutes (`asdict(Result)`) | 3 JSON dans `backend/tests/golden/` |
| `scripts/make_golden_api.py` | Génère les bundles contrat v1.0 (`{contract_version, topology, graph, result}`) pour les 8 topologies | 8 JSON dans `backend/tests/golden_api/` |
| `scripts/make_golden_http.py` | Rejoue 10 requêtes via `TestClient` et capture le schéma OpenAPI | 11 JSON dans `backend/tests/golden_http/` |
| `scripts/build_maps.py` | Exécute le balayage offline (complet ou `--quick`) et génère les cartes + `index.json` avec provenance git/CoolProp/package | 16 JSON + `index.json` dans `--output` (défaut `output/maps/`) |

### 6.3 Documentation et sorties générées (`docs/`, `output/`, `AGENTS.md`)

- **`AGENTS.md`** : charte d'ingénierie du projet (15 règles strictes, stack technique, faits spécifiques à l'eau R718, règles de portabilité).
- **`docs/ROADMAP.md`** : feuille de route structurée par phases (DONE + Phases A à G) et table `STATUS` tenue à jour.
- **`docs/contract.md`** : source de vérité du contrat JSON v1.0 (règles générales, politique de versionnage, tables de tous les modèles, unités, règles de graphe, API HTTP v1).
- **`docs/maps_schema.md`** : spécification du schéma v1 des cartes de sélection exportées (`T_evap_C`, `T_cond_C`, `winner`, `winner_basis`, `parsimonious_winner`, `value`, `margin`, `n_compression_stages`, `free_cooling_possible`, `units`, `provenance`).
- **`output/step4b_sweep.csv`** : tableau CSV (17 lignes actuellement, incluant en-tête) issu d'une exécution `--quick` de `examples/step4b_selection_map.py`.
- **`output/maps/`** : contient **16 fichiers JSON** de cartes (`{exergy_efficiency,primary_cop}__{waste,boiler}__{none,illustrative}{,__parsimonious}.json`) datant d'une exécution `--quick` de `examples/step4b_selection_map.py`. **Observation factuelle** : `output/maps/index.json` n'est pas présent dans `output/maps/` actuellement (il est créé uniquement par `scripts/build_maps.py`, tandis que `examples/step4b_selection_map.py` ne le génère pas ; `api/maps_store.py` fonctionne dans les deux cas car il scanne `*.json` en excluant `index.json`).

---

## 7. État d'avancement actuel

### 7.1 Implémenté et testé

Aligné sur `docs/ROADMAP.md` (`DONE`, `A0`, `A1`, `B1`–`B5`) :
- **Cœur physique (`r718_cycles/`, Phases 1 à 5a + A0)** :
  - Wrapper `CoolPropBackend` / `PropertyBackend` avec gestion de domaine et vitesse du son sans branche liquide parasite.
  - Composants purs `compress` et `ejector_point` / `ejector_sections` (HEM 1D).
  - 8 topologies complètes avec numérotation contiguë `1..N`, `role` déterministes, champs par étage (`stage_suction_volume_flows_m3_per_s`, `stage_intercooler_duties_W`) et graphes `graph_for`.
  - Évaluation des 20 critères transversaux (`criteria/`), optimisation de $P_{\text{int}}$ (`optimization/`), et balayages/sélection/parcimonie/sensibilité/break-even/export cartes (`sweeps/`).
- **API HTTP v1 (`api/`, Phase A1)** :
  - 10 endpoints `/api/v1/*`, validation stricte à la frontière, sérialisation sans `NaN`/`Infinity`, cache LRU thread-safe (`X-Cache`), timeout 504, CORS localhost, logs JSON structurés, snapshots OpenAPI et golden HTTP.
- **Interface utilisateur (`frontend/`, Phases B1 à B5)** :
  - Pages Simulator (graphe React Flow, panneaux paramètres/nœuds/résultats, sauvegarde/chargement JSON, diagrammes $p$-$h$ et $T$-$s$ SVG), Comparison (comparaison multi-bases non classée), Selection maps (heatmaps et provenance).
- **Tests** : `387 passed` (`pytest`) + `16 passed` (`vitest`) + `tsc --noEmit` OK.

### 7.2 Partiel / Illustratif / `# TODO: verify source`

1. **Paramètres et efficacités illustratifs (`# TODO: verify source`)** :
   - Aucune valeur issue de la littérature n'est encore intégrée : les jeux de référence (`api/presets.py`, `scripts/build_maps.py`, `scripts/make_golden*.py`, `backend/examples/*.py`, `backend/tests/*.py`, `frontend/scripts/contract_smoke.ts`) utilisent des fixtures explicites : `eta_is = 0.7`, `eta_nozzle = 0.9`, `eta_mix = 0.95`, `eta_diffuser = 0.9`, `eta_pump = 0.7`, `condenser_pinch_K = 10.0`, `work_coefficient = 0.5`, `tip_speed_m_per_s = 350.0`, `primary_energy_per_electric = 2.5`, `primary_energy_per_heat = 0.0` (`waste`) / `1.11` (`boiler`), `T0_K = 308.15`.
   - Dans `r718_cycles/cycles/__init__.py`, toutes les `ParameterSpec` d'efficacités portent `# TODO: verify source` ; dans `api/topology.py` (lignes 60–61), tout paramètre marqué `illustrative=True` reçoit dynamiquement `" TODO: verify source"` dans sa description s'il ne la contient pas déjà (cas de `simple_stage.eta_is`, où le marqueur est un commentaire Python).
   - Toutes les cartes dans `output/maps/` portent `"illustrative": true`.
2. **`T_source_K` dans `Conditions`** : présent dans le contrat v1.0, mais uniquement répercuté dans `Result.parameters_used` (`conditions_used = ["T_evap_K", "T_cond_K", "Q_evap_W"]` dans `api/topology.py`).
3. **Paramètres dynamiques des cascades dans le panneau de paramètres (`ParameterPanel.tsx`)** : l'interface indique explicitement `"Intermediate pressures (P_int_k_Pa) are not exposed in this version."` ; seul `n_stages` est éditable dans le panneau global (pressions intermédiaires égales par défaut, bien que `NodeSidePanel.tsx` sache afficher les paramètres `P_int_*` listés sur les nœuds).
4. **Diagrammes $p$-$h$ / $T$-$s$** : implémentés en `<svg>` natif (`PhDiagram.tsx`, `TsDiagram.tsx`) plutôt qu'avec Plotly/ECharts ; sur `ComparisonPage.tsx`, les diagrammes $p$-$h$ superposés mentionnés en B4 ne sont pas présents (la page affiche tableau, barres COP par base, provenance et avertissements).
5. **Répertoire `output/maps/`** : peuplé avec 16 cartes `--quick` sans `index.json` (générable avec `scripts/build_maps.py`).

### 7.3 Planifié / Non implémenté (`open` et `out of scope` selon `docs/ROADMAP.md`)

| Phase / Étape | Statut (`ROADMAP.md`) | Contenu planifié ou hors périmètre |
|---|---|---|
| **B6 (6f)** | `open` | États de chargement/erreur complets, accessibilité clavier complète, internationalisation FR/EN par fichiers de ressources, test smoke Playwright, CI (type-check + build + tests). |
| **C1** | `open` | Pertes de charge vapeur et dimensionnement de conduites (Darcy-Weisbach compressible, facteurs de frottement et $K$ requis, pénalité de COP et diamètre minimal par kW). |
| **C2** | `open` | Échangeurs de chaleur avec pincement, LMTD / $\varepsilon$-NTU, $UA$, surface, approche et option condenseur à contact direct (pulvérisation / barométrique). |
| **C3** | `open` | Destruction d'exergie par composant (compresseur, sections éjecteur, vannes, échangeurs, ballon, pompe, condenseur) avec bilan exergétique fermé à `1e-6` et diagramme cascade UI. |
| **C4** | `open` | Gaz incondensables et pénalité de purge (modèle paramétrique avec `TODO` source). |
| **C5** | `open` | Backend de propriétés `IF97` (et optionnellement tabulé) derrière `PropertyBackend`, comparatif de précision vs CoolProp, sélectionnable par requête (prérequis Pyodide/WASM). |
| **D1** | `open` | Compresseur centrifuge 1D (niveau 2) : vitesse/diamètre spécifiques (type Cordier), travail d'Euler, triangles des vitesses, limites Mach/vitesse périphérique, $\eta_{\text{is}}$ en sortie par point fixe, marges pompage/blocage. |
| **D2** | `open` | Éjecteur niveau 2 : vitesse d'aspiration non nulle + tuyère secondaire, mélange à section constante avec choc vs pression constante, blocage critique, courbes hors-design, optimisation géométrique `scipy`, modèle hors équilibre (ligne de Wilson) si sourcé, cas de validation. |
| **D3** | `open` | Nouvelles topologies : éjecteurs multi-étagés (série/parallèle), éjecteur inter-compresseurs, double évaporateur, détente par éjecteur + compression bi-étagée, compresseur avec économiseur. |
| **D4** | `open` | Répartitions de pression inégales pour $N$ étages (SLSQP sur fractions log-pression) et optimisation conjointe `(N, split)`. |
| **D5** | `open` | Optimisation multi-objectif (`pymoo` ou `Optuna`, hors du cœur physique) et fronts de Pareto JSON. |
| **E1–E3** | `open` | Contexte datacenter/industrie : températures sèche/humide ambiantes, tour aéroréfrigérante / dry cooler, free-cooling, stockage thermique, référence HFO/HFC, absorption LiBr-eau, adsorption silice/eau, indicateurs `PUE` partiel, `WUE`, `ERE`, `CLF` sur profils horaires. |
| **E4** | `out of scope` | Comportement dynamique (export Modelica/FMU) — explicitement hors périmètre sauf demande dédiée. |
| **F1–F4** | `open` | F1 : remplacement des fixtures illustratives par valeurs sourcées (en attente de références utilisateur) ; F2 : suite de validation sur résultats publiés ; F3 : incertitudes & robustesse (Monte-Carlo / LHS, Sobol / Morris) ; F4 : pont CFD OpenFOAM (après D2). |
| **G1–G3** | `open` | G1 : générateur de rapports Markdown/PDF traçables ; G2 : `ruff`, `mypy` strict sur `r718_cycles`, CI, Docker/compose, README, page générée des hypothèses/limitations, releases ; G3 : évaluation déploiement (statique + backend Python vs Pyodide, portage Rust uniquement si goulet d'étranglement avéré). |
