# Spike — `open_base` maison reconstruit en réseau TESPy (JSON modeler)

Faisabilité, hors API/UI : le cycle ouvert à contact direct
`open_base` (solveur maison séquentiel) peut-il être reconstruit
comme modèle JSON du modeler avec les composants du catalogue,
à statut et résultats égaux à 1e-6 relatif près, sans correction
cachée hors réseau ? Prototype : `scripts/spike_open_base.py`
(`PYTHONPATH=backend python scripts/spike_open_base.py`).

## Verdict

**Oui, faisable** — à deux conditions déclarées, toutes deux du
même statut que la règle de débit de l'adaptateur de conditions
(fusion adaptateur/template) : (1) le rendement de pompe TESPy est
traduit par l'adaptateur (`eta_s` effectif calculé par `props.py`
pour reproduire exactement le travail incompressible maison) ;
(2) l'enceinte condenseur est fermée par une spécification
d'enthalpie de saturation calculée par l'adaptateur. Avec ces
deux traductions déclaratives : **pire écart relatif 4,6e-09** sur
9 points résolus (COP, puissances, débits, 11 points d'état) et
gardes d'entrée alignées 3/3. Sans la traduction de pompe
(`eta_s = eta_pump` tel quel) : écart COP jusqu'à **3,2e-05** —
le seul vrai écart de modélisation, borné et expliqué ci-dessous.
La variante « condenseur = EquilibriumSeparator » échoue (branche
fausse convergée, §4).

## 1. Le solveur maison : équations, inconnues, imposés

`backend/r718_cycles/cycles/open_base.py` est une chaîne explicite
(sans itération) sur le backend `props.py`. Trois boucles couplées
par deux enceintes à contact direct (pas de paroi) :

- **vapeur** : évaporateur (P_evap) → compresseur → condenseur (P_cond) ;
- **boucle froide** : liquide du fond évaporateur → pompe froide →
  charge (Q_evap) → détendeur → spray dans l'évaporateur ;
- **boucle chaude** : liquide du fond condenseur → pompe chaude →
  puits (Q_cond) → détendeur → spray dans le condenseur ;
- **appoint condensat** : fond condenseur → détendeur → évaporateur,
  débit `m_v` identique au débit vapeur.

Grandeurs imposées (conditions + paramètres, unités SI) :
`T_evap_K`, `T_cond_K`, `Q_evap_W`, `eta_is`, `T_cold_return_K`,
`T_hot_return_K`, `P_cold_loop_Pa`, `P_hot_loop_Pa`,
`eta_pump_cold`, `eta_pump_hot`.

Inconnues résolues séquentiellement (états par appels `props`) :

| # | état / débit | équation maison |
|---|---|---|
| 1 | vapeur évap. | saturée `(T_evap, x=1)` |
| 2 | refoulement comp. | `eta_is` constant à `P_cond` (`compressor_models`) |
| 3 | liquide fond évap. | saturé `(T_evap, x=0)` |
| 4 | sortie pompe froide | `h4 = h3 + v_f(3)·(P_cold_loop − P_evap)/eta_pump_cold` |
| 5 | retour charge | `(P_cold_loop, T_cold_return)` |
| 6 | spray froid | détente isenthalpique `h6 = h5` vers `P_evap` |
| 7 | liquide fond cond. | saturé `(T_cond, x=0)` |
| 8 | sortie pompe chaude | `h8 = h7 + v_f(7)·(P_hot_loop − P_cond)/eta_pump_hot` |
| 9 | retour puits | `(P_hot_loop, T_hot_return)` |
| 10 | spray chaud | `h10 = h9` vers `P_cond` |
| 11 | appoint | `h11 = h7` vers `P_evap` |
| — | `m_cold` | `Q_evap/(h5 − h4)` |
| — | `m_vapor` | bilan évaporateur : `(Q_evap + W_pompe_froide)/(h1 − h7)` |
| — | `m_hot` | bilan condenseur : `m_vapor·(h2 − h7)/(h7 − h10)` |

Bilans d'enceinte (adiabatiques, pas d'autre terme) :
évaporateur `m_cold·h6 + m_v·h11 = m_cold·h3 + m_v·h1` ;
condenseur `m_v·h2 + m_hot·h10 = (m_v + m_hot)·h7`.
Sorties : `COP_machine = Q_evap/(W_comp + W_pompes)` (champ `cop`),
`COP_cycle = Q_evap/W_comp` (diagnostic), `Q_cond` par le puits.
Gardes `infeasible` : retour froid ≤ T_evap, retour chaud ≥ T_cond,
pressions de boucle ≤ saturations, rendements hors (0,1],
écarts d'enthalpie ≤ 0 ; `out_of_domain` sous le point triple.

Point clé pour la reconstruction : les trois débits de boucle sont
les seules « inconnues globales » — chaque état est épinglé par
une saturation, une pression imposée, une température imposée ou
une détente isenthalpique. Le réseau TESPy doit donc exposer
exactement ces épingles et laisser les bilans d'enceinte fermer
les débits.

## 2. Reconstruction TESPy (JSON modeler, composants du catalogue)

### Enceintes à contact direct

- **Évaporateur = `Merge` (spray froid + appoint) → `EquilibriumSeparator`**
  (sortie liquide → pompe froide, sortie vapeur → compresseur).
  C'est le motif bouteille flash déjà éprouvé : le séparateur
  impose les deux phases saturées à la pression d'enceinte ;
  `T = T_evap` sur la jambe vapeur épingle la pression. Les deux
  bilans (masse, énergie) du mélangeur+séparateur déterminent le
  débit d'appoint (= débit vapeur) connaissant le débit froid.
- **Condenseur = `Merge` (refoulement compresseur + spray chaud) →
  `Splitter`** (branche pompe chaude, branche appoint). Aucune
  jambe vapeur ne sort : toutes les fermetures doivent venir du
  bilan d'énergie du mélangeur. La condition physique « liquide
  de fond saturé » est portée par une **spécification d'enthalpie
  `h = h_f(P_cond)` sur la connexion mélangée**, calculée par
  l'adaptateur depuis `props.py` (même statut déclaratif que la
  règle de débit massique de l'adaptateur : donnée du template, pas
  de calcul caché — le réseau résout tout le reste). Cette
  équation ferme `m_hot`. La variante `EquilibriumSeparator` sur
  le condenseur est mesurée au §4 : elle ne ferme pas.

### Boucles et échange entre boucles

- Pompes : `Pump` catalogue, pression de refoulement imposée par
  spécification `p` sur la connexion de sortie, rendement traduit
  (§3). Charge froide : `SimpleHeatExchanger` avec `Q = Q_evap_W`
  (paramètre) **et** `T = T_cold_return` sur la sortie — les deux
  épingles ensemble déterminent `m_cold` par le bilan du réseau.
  Puits chaud : échangeur **sans** `Q` imposé, `T = T_hot_return`
  seulement ; `Q_cond` reste un résultat (miroir exact de la
  maison). Détentes : `Valve` isenthalpiques ; les pressions
  aval (P_evap/P_cond) viennent des égalités de pression des
  nœuds (Merge/Splitter/séparateur), comme dans les réseaux de
  référence.
- **Appoint/échange d'eau** : la branche appoint est la seconde
  sortie du `Splitter` condenseur → `Valve` → entrée du `Merge`
  évaporateur. Son débit n'est imposé nulle part : il sort du
  bilan de masse de l'évaporateur (entrée spray = débit froid
  connu, sorties = liquide froid + vapeur compresseur), soit
  exactement la fermeture maison. Aucune source/puits externe :
  le réseau est fermé en masse (les trois boucles s'échangent
  l'eau par les deux enceintes), à l'exception des deux flux
  d'énergie `Q_evap` (imposé) et `Q_cond` (résultat).

### Fermeture des degrés de liberté

Épingles réseau : saturation évaporateur (`T` jambe vapeur +
séparateur), `p = P_cond` au refoulement, `h = h_f(P_cond)` au
condenseur, `p` aux deux refoulements de pompe, `Q` + `T` à la
charge, `T` au puits, rendements `eta_s` (compresseur, pompes
traduites). TESPy résout à 0 DOF confirmé par la convergence
sans erreur de sous-détermination sur toute la grille.
Deux artifices honnêtes, mesurés : un `CycleCloser` **identité**
sur la jambe de refoulement (TESPy exige une ancre Source/Closer
pour propager la composition dans une boucle fermée par des
nœuds — état inchangé, aucun effet physique) et des
**estimations initiales de débits** génériques calculées par
`props.py` (`initial_guesses`, jamais des spécifications) —
sans elles, le point `Q = 5 MW` ne converge pas.

## 3. Le seul écart de modélisation : la pompe

La maison impose `w = v_f(aspiration)·Δp/eta_pump` (incompressible,
`v` au point aspiré). `Pump.eta_s` TESPy impose
`w = (h(p2, s1) − h1)/eta_s`, soit `∫v dp` le long de l'isentropique
— `v` varie (très peu) avec la pression. Mesure (micro-sonde,
aspiration liquide saturé 10 °C → 101325 Pa, eta=0,30) :
`h4` à 1,4e-07 relatif de la maison, mais travail à 1,8e-05 —
l'écart se concentre dans le petit travail de pompe et remonte
dans `COP_machine` au prorata de la part des pompes.

Traduction d'adaptateur (retenue) : `eta_s_eff =
eta_pump·(h(p2,s(P1,h1)) − h1) / (v_f(P1,h1)·Δp)`, calculé par
`props.py` aux états aspirés (liquide saturé des deux enceintes,
connu des conditions). Le réseau résout ensuite sa pompe comme
toujours ; la traduction est une donnée de template déclarée
(à écrire comme règle `pump_eta` de l'adaptateur), pas un
ajustement de résultat. C'est la seule entorse à « eta_s =
eta_pump tel quel », et elle est nécessaire pour tenir 1e-6
(§4). Alternative composant custom : §5.

## 4. Résultats sur grille (statuts et nombres)

Grille du script : nominal SERENADE (15/40 °C, 9 kW), 1 MW,
boucles à Δp faible (×1,1 saturation) et fort (5 bar, T_cond
80 °C), retours serrés (±1 K), Q ∈ {100 W, 5 MW}, eta aux bords
(0,05…1), + 3 points de garde. Écarts relatifs maximaux sur
{COP_machine, COP_cycle, W_elec, Q_cond, m_vapor, m_cold, m_hot,
m_makeup, T/p/h des 11 points} :

| point | pompe naive (`eta_s=eta_pump`) | pompe traduite (`eta_s_eff`) |
|---|---|---|
| serenade | 3,9e-06 | 2,3e-09 |
| nominal-1MW | 5,0e-06 | 1,1e-11 |
| low-dp-loops | 2,5e-09 | 2,4e-09 |
| high-dp-loops | 3,2e-05 | 5,8e-11 |
| tight-cold-return | 1,1e-05 | 2,4e-09 |
| tight-hot-return | 9,4e-06 | 2,3e-09 |
| tiny-Q / huge-Q | 3,9e-06 | 4,6e-09 / 2,3e-09 |
| eta-edges | 8,1e-06 | 2,3e-09 |

Statuts : les 3 gardes maison (`infeasible`) sont rejetées côté
modèle par les gardes déclaratives équivalentes (à écrire comme
gardes d'adaptateur) ; tous les points admissibles convergent
des deux côtés. Aucun point « ok d'un côté, échec de l'autre ».

Variante condenseur `EquilibriumSeparator` (jambe vapeur en
reflux vers le mélangeur) : un DOF manquant tel quel (la qualité
d'entrée du séparateur est précisément l'inconnue que la
spécification d'enthalpie épinglait) ; reflux épinglé à débit
nul, le solveur **converge vers une branche fausse** (`m_hot`
à +150 %). Le séparateur est donc la mauvaise primitive pour
une enceinte sans jambe vapeur — le couple Merge+Splitter+`h`
est la représentation retenue.

## 5. Bloquant précis et coût d'un composant custom

Aucun bloquant dur (composant manquant / équation non supportée)
pour l'architecture retenue. Le seul écart est sémantique —
`Pump.eta_s ≠` travail incompressible maison — traité par la
traduction d'adaptateur du §3 (quelques lignes `props.py` dans
une règle déclarative). Si l'on exigeait `eta_s = eta_pump`
littéral, il faudrait un composant custom : sous-classe TESPy de
`Pump` portant `w = v(p_in,h_in)·Δp/eta` (≈ 40 lignes
d'équation), son entrée au catalogue du modeler (introspection
`tespy.components`, construction et validation des ports
variables) et ses tests — estimation **1 à 2 jours**. Non
recommandé : la traduction d'adaptateur est déjà prototyée,
mesurée, et cohérente avec le principe « les conditions se
traduisent en données du modèle ».

## 6. Report aux quatre autres cycles `open_*`

Les quatre cycles ouverts partagent les mêmes enceintes à
contact direct et les mêmes boucles ; la réponse se reporte,
avec les risques propres notés :

| cycle | report | ajout propre / risque |
|---|---|---|
| `open_ejector_evap` | Oui | Éjecteur évaporateur (catalogue, précédent template `c1_ejector`) entre pompe froide et les deux ballons `sep2`/`sep1` (même motif Merge+Separator) ; pression de décharge `P_d` à épingler comme les autres pressions intermédiaires. |
| `open_ejector_evap_two_stage` | Oui | Idem + compression bi-étagée à refroidisseur fermé : règle de bande de saturation déjà éprouvée (motif bouteille flash). |
| `open_ejector_evap_cond` | Oui | Second éjecteur côté condenseur (motif pompe chaude) ; l'enceinte condenseur reste Merge+Splitter+`h`, l'éjecteur décharge à `P_cond` épinglée. |
| `open_ejector_expansion` | Oui | Éjecteur en détente (motif = branche appoint du Splitter) + ballon `sep` intermédiaire (Merge+Separator), retour liquide par détendeur : toutes les primitives sont déjà éprouvées ci-dessus. |

Report commun, indépendant du cycle : les deux traductions
déclaratives (pompe `eta_s_eff`, saturation condenseur par `h`),
l'ancre `CycleCloser` de propagation, les estimations initiales
de débits aux grandes puissances, et le mapping gardes maison ↔
gardes d'adaptateur. Le risque résiduel par cycle est la
stratégie d'épinglage des pressions intermédiaires d'éjecteur
(`P_d`) et la convergence du réseau couplé éjecteur+vaisseaux —
à éprouver cycle par cycle, comme pour les cycles fermés.

## Reproduction

```bash
PYTHONPATH=backend python scripts/spike_open_base.py
# VERDICT: PASS corrected/hspec within 1e-6 ; naive pump and
# separator-condenser variants fail
```

## Décision pour la templating ultérieure (2026-12-24)

Quand `open_base` sera templaté : utiliser le `eta_s` **natif**
TESPy, sans traduction d'adaptateur ; documenter l'écart COP
(max mesuré 3,2e-05 relatif) et régler la parité du template à
**5e-05**. La traduction `eta_s_eff` du §3 reste la voie si une
parité plus serrée est exigée plus tard.
