# Glossaire

Terminologie français/anglais du projet. Les identifiants, clés JSON, statuts
et rôles restent en anglais (AGENTS.md, règle 16).

## Termes généraux

| Terme FR | Term EN | Symbole / unité |
|---|---|---|
| état d'arrêt | stagnation state | h0, J/kg |
| enthalpie d'arrêt (totale) | stagnation enthalpy | h0, J/kg |
| enthalpie massique | specific enthalpy | h, J/kg |
| entropie massique | specific entropy | s, J/(kg K) |
| titre de vapeur | vapor quality | x, 1 |
| densité (masse volumique) | density | rho, kg/m3 |
| débit massique | mass flow rate | m_dot, kg/s |
| flux massique | mass flux | G, kg/(m2 s) |
| pression d'arrêt | stagnation pressure | P0, Pa |
| pression de saturation | saturation pressure | Psat, Pa |
| point triple | triple point | Ttriple, K |
| point critique | critical point | Tcrit, K |
| dôme de saturation | saturation dome | — |

## Composants et écoulements

| Terme FR | Term EN | Symbole / unité |
|---|---|---|
| tuyère motrice | motive nozzle | — |
| débit moteur / aspiré | motive / suction flow | m_m / m_s, kg/s |
| taux d'entraînement | entrainment ratio | w, 1 |
| écoulement secondaire | secondary flow | — |
| chambre de mélange | mixing chamber | — |
| diffuseur | diffuser | — |
| col (de la tuyère) | throat | — |
| détente isentropique | isentropic expansion | — |
| condenseur | condenser | — |
| évaporateur | evaporator | — |
| ballon flash | flash tank | — |
| échangeur intermédiaire | intercooler | — |
| séparateur | separator | — |
| détendeur | expansion valve | — |
| refoulement | discharge | — |
| rendement isentropique | isentropic efficiency | eta_is, 1 |
| travail massique | specific work | J/kg |
| rapport de pression | pressure ratio | 1 |
| température de refoulement | discharge temperature | K |
| débit volumique aspiré | suction volume flow | m3/s |
| flux thermique | heat flow | W |
| surchauffe motrice | motive superheat | K (écart) |
| condensat pompé | pumped condensate | — |
| désurchauffe | desuperheating | — |
| compression humide | wet compression | — |
| point de conception | design point | — |
| racine de fermeture | closure root | — |
| encadrement de la racine | root bracket | — |
| bissection | bisection | — |
| section dorée | golden-section search | — |
| base de COP | cop_basis (contract key) | electric / thermal / hybrid |

## Balayages, critères et sélection

| Terme FR | Term EN | Symbole / unité |
|---|---|---|
| grille de balayage | sweep grid | — |
| balayage (paramètres) | sweep | — |
| variante | variant | — |
| contrainte | constraint | — |
| violation | violation | — |
| inconnu (critère absent) | unknown | — |
| faisable | feasible | — |
| parcimonie | parsimony | — |
| seuil de rentabilité | break-even | — |
| carte de sélection | selection map | JSON |
| gagnant / dauphin | winner / runner-up | — |
| marge relative | margin | 1 |
| énergie primaire | primary energy | W |
| exergie | exergy | W |
| rendement exergétique | exergy efficiency | 1 |
| roue (de compresseur) | wheel | 1 |
| nombre de Mach en tête | tip (Mach) | 1 |
| optimum | optimum | — |
| pression intermédiaire | intermediate pressure | Pa |
| moyenne géométrique | geometric mean | Pa |
| frontière de faisabilité | feasibility boundary | — |
| sensibilité aux limites | constraint sensitivity | — |

## Notations du modèle d'éjecteur

Voir `ejector_model.md` §2 pour les définitions complètes.

| Symbole | Signification | Unité |
|---|---|---|
| h | enthalpie massique statique | J/kg |
| h0 | enthalpie massique totale (d'arrêt) = h + u²/2 | J/kg |
| P, s, rho | pression, entropie massique, masse volumique | Pa, J/(kg K), kg/m3 |
| u | vitesse | m/s |
| x | titre de vapeur | 1 |
| A | section de passage | m2 |
| w | taux d'entraînement = m_s / m_m | 1 |
| eta_n, eta_mix, eta_d | rendements tuyère, mélange, diffuseur | 1 |
| G | flux massique | kg/(m2 s) |

## Rôles d'états (identifiants du contrat, en anglais)

Un rôle est stable et fait partie du contrat JSON ; les rôles internes
n'apparaissent sur aucune arête du graphe. Liste complète des rôles produits
par les huit topologies (vérifiée en exécutant chaque exemple documenté) :

| Rôle | Signification | Arête du graphe |
|---|---|---|
| `evap_outlet` | sortie évaporateur / aspiration compresseur ou éjecteur | oui |
| `evap_inlet` | entrée évaporateur (sortie détendeur) | oui |
| `cond_outlet` | sortie condenseur (liquide, se divise pompe/détendeur) | oui |
| `comp_discharge` | refoulement du compresseur unique | oui |
| `comp1_discharge`, `comp2_discharge`, `comp3_discharge` | refoulement du compresseur de l'étage k | oui |
| `tank{k}_inlet` | entrée du ballon flash k (après détente) | oui |
| `tank{k}_liquid_out` | sortie liquide du ballon k | oui |
| `tank{k}_vapor_out` | sortie vapeur du ballon k | oui |
| `intercooler{k}_outlet` | sortie de l'échangeur intermédiaire k | oui |
| `sep_vapor_out`, `sep_liquid_out` | sorties vapeur / liquide du séparateur | oui |
| `ejector_outlet` | refoulement de l'éjecteur | oui |
| `gen_outlet` / `generator_outlet` | sortie générateur (vapeur motrice) | oui |
| `pump_outlet` | refoulement de la pompe à condensat | oui |
| `nozzle_exit` | sortie de tuyère motrice | non (interne) |
| `mixing_section` | section de mélange à pression constante | non (interne) |

Voir `contract.md` pour les débits par rôle et `ejector_model.md` pour le
cycle éjecteur.
