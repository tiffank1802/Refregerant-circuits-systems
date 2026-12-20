# Glossaire (brouillon — à compléter au lot 6)

Terminologie français/anglais du projet. Les identifiants, clés JSON, statuts
et rôles restent en anglais (AGENTS.md, Rule 16).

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
| dôme de saturation | saturation dome | — |
| base de COP | cop_basis (contract key) | electric / thermal / hybrid |

## Rôles d'états (identifiants du contrat, en anglais)

`evap_outlet`, `evap_inlet`, `cond_outlet`, `comp_discharge`, `comp{k}_discharge`,
`nozzle_exit`, `mixing_section`, `ejector_outlet`, `gen_outlet` / `generator_outlet`,
`pump_outlet`, `sep_vapor_out`, `sep_liquid_out`, `tank{k}_inlet`,
`tank{k}_liquid_out`, `tank{k}_vapor_out`, `intercooler{k}_outlet`.
Voir `docs/contract.md` et `docs/ejector_model.md`.

## Termes des lots 3-4 (brouillon)

| Terme FR | Term EN | Symbole / unité |
|---|---|---|
| ballon flash | flash tank | — |
| détendeur | expansion valve | — |
| échangeur intermédiaire | intercooler | — |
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
| gagnant /dauphin | winner / runner-up | — |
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
