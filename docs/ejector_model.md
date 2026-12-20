# Modèle 1D de l'éjecteur à vapeur d'eau (R718)

> **Statut du document.** Il décrit le modèle tel que je l'ai spécifié à l'agent.
> Les équations suivent la théorie 1D classique des éjecteurs (tuyère, mélange, diffuseur),
> mais **les choix de modélisation sont ceux du projet, pas ceux d'un article précis**, et le modèle
> n'est pas encore validé sur un cas publié. L'agent doit confronter ce document au code réel
> (voir §8) et signaler les écarts sans modifier ni le code ni le document en silence.

---

## 1. Vue d'ensemble

Le modèle est découpé en **quatre parties physiques**, auxquelles s'ajoutent **deux couches de calcul**
qui n'ont pas de sens physique propre mais servent à l'exploiter.

```mermaid
flowchart LR
    M["Vapeur motrice (h_m, P_m)<br/>état d'arrêt"]
    S["Aspiration (h_s, P_s)<br/>état d'arrêt, vitesse nulle"]
    N1["[1] Tuyère motrice<br/>détente jusqu'à P_s"]
    N2["[2] Écoulement secondaire<br/>au repos à P_s"]
    MIX["[3] Mélange<br/>pression constante = P_s"]
    DIFF["[4] Diffuseur<br/>ralentissement + recompression"]
    OUT["Sortie (P_out, h0_mix)<br/>vitesse ≈ 0"]
    M --> N1
    S --> N2
    N1 -->|"u_1, état 1 (P_s, h_1)"| MIX
    N2 --> MIX
    MIX -->|"u_mix, état (P_s, h_mix)"| DIFF
    DIFF --> OUT
    subgraph CALC["Couches de calcul"]
        DIM["[5] Dimensionnement : sections col, sortie de tuyère, mélange<br/>(à partir des états ci-dessus)"]
        CLOSE["[6] Fermeture du cycle : taux d'entraînement w satisfaisant<br/>une condition du cycle"]
    end
```

| N° | Partie | Rôle | Type de calcul |
|----|--------|------|----------------|
| 1 | Tuyère motrice | Transformer l'enthalpie de la vapeur motrice en énergie cinétique | Détente isentropique corrigée par un rendement |
| 2 | Écoulement secondaire | Fournir la vapeur aspirée à la pression P_s | Hypothèse : au repos |
| 3 | Chambre de mélange | Mélanger les deux flux | Bilans de quantité de mouvement et d'énergie |
| 4 | Diffuseur | Convertir l'énergie cinétique en pression | Recompression corrigée par un rendement |
| 5 | Dimensionnement | Obtenir les sections (col, sortie de tuyère, mélange) | Bilans de masse, flux critique |
| 6 | Fermeture du cycle | Déterminer w | Recherche de racine à une inconnue |

---

## 2. Notations et conventions

| Symbole | Signification | Unité |
|---------|---------------|-------|
| h | enthalpie massique **statique** | J/kg |
| h0 | enthalpie massique **totale** (d'arrêt) = h + u²/2 | J/kg |
| P | pression | Pa |
| s | entropie massique | J/(kg·K) |
| ρ | masse volumique | kg/m³ |
| u | vitesse | m/s |
| x | titre de vapeur | – |
| ṁ | débit massique | kg/s |
| A | section de passage | m² |
| w | taux d'entraînement = ṁ_s / ṁ_m | – |
| η_n, η_mix, η_d | rendements de tuyère, de mélange, de diffuseur | – |

**Indices.** `m` : fluide moteur (état d'arrêt) ; `s` : fluide aspiré (état d'arrêt) ;
`1` : sortie de tuyère motrice ; `1s` : même pression que `1` mais détente isentropique ;
`mix` : état statique dans la section de mélange ; `out` : sortie du diffuseur ;
`out,s` : état du diffuseur après recompression idéale partielle (voir E10).

**Propriétés.** Toutes les propriétés de l'eau viennent de CoolProp (formulation IAPWS-95), via le module
`props.py` (seul module autorisé à importer CoolProp).

---

## 3. Hypothèses communes à toutes les parties

1. Régime **permanent** (stationnaire).
2. Écoulement **unidimensionnel** : une seule valeur de chaque grandeur par section.
3. **Adiabatique** : aucun échange de chaleur avec les parois ni avec l'extérieur.
4. Aucun travail échangé, énergie potentielle négligée.
5. **Équilibre homogène (HEM)** : en zone diphasique, les deux phases ont la même vitesse, la même
   température et sont à l'équilibre thermodynamique. L'état local est entièrement défini par deux
   propriétés, par exemple (P, h).
6. Les rendements sont des **constantes** fournies par l'utilisateur (aucune valeur par défaut tirée
   de la littérature : ce sont des paramètres requis, marqués `# TODO: verify source` dans les tests).
7. Point de **conception** unique : la géométrie est une conséquence du cas calculé, pas une entrée.

---

## 4. Les quatre parties physiques

### 4.1 Tuyère motrice

**Entrées** : état d'arrêt moteur (h_m, P_m), pression d'aspiration P_s, rendement η_n.

**Calcul**

```
(E1)  s_m   = s(h_m, P_m)                       entropie de l'état moteur
(E2)  h_1s  = h(P_s, s_m)                       enthalpie après détente isentropique jusqu'à P_s
(E3)  h_1   = h_m − η_n · (h_m − h_1s)          enthalpie réelle en sortie de tuyère
(E4)  u_1   = √( 2 · (h_m − h_1) )              vitesse de sortie
```

L'état de sortie est (P_s, h_1) : on en déduit le titre x_1 et la masse volumique ρ_1.

**Hypothèses propres à cette partie**
- La pression de sortie de la tuyère est **égale à la pression d'aspiration P_s** (tuyère « adaptée »).
- Le rendement est défini sur les enthalpies : η_n = (chute réelle) / (chute isentropique).
- La vitesse à l'entrée est nulle (on part de l'état d'arrêt) : par construction h_1 + u_1²/2 = h_m,
  donc l'énergie totale est conservée. Dans les cycles, l'état moteur est construit comme un état
  d'arrêt (sat. vapeur à `T_gen`, ou surchauffé à `T_gen + ΔT_sur` si l'option est donnée) :
  `h_m` en est l'enthalpie.
- Pas de choc dans la tuyère, pas de condensation retardée (HEM).
- Garde supplémentaire : si la chute isentropique `h_m − h_1s` est nulle ou négative, le calcul
  renvoie le statut `infeasible`.

**Conséquence importante pour l'eau.** Une détente de la vapeur saturée à 120 °C jusqu'à 0,87 kPa
produit un titre de l'ordre de 0,8 (donc environ 20 % de liquide en équilibre) et une vitesse de l'ordre
de 1 100 m/s. En réalité, la condensation est retardée (vapeur métastable puis condensation brutale) :
le HEM est ici une hypothèse forte (voir §7).

### 4.2 Écoulement secondaire (aspiration)

```
(E5)  u_s = 0,    h_s0 = h_s     (l'état d'aspiration est un état d'arrêt à la pression P_s)
```

**Hypothèses propres à cette partie**
- La vapeur aspirée est **au repos** à P_s : il n'y a pas de tuyère d'aspiration et le fluide n'est
  pas accéléré avant le mélange.
- Aucun blocage de l'écoulement secondaire n'est modélisé : w est un résultat algébrique, pas une limite.

C'est une simplification qui surestime légèrement les performances (voir §7).

### 4.3 Chambre de mélange (pression constante)

**Entrées** : u_1 et h_m (tuyère), h_s, P_s, taux d'entraînement w, rendement η_mix.

**Calcul**

```
(E6)  u_mix  = η_mix · u_1 / (1 + w)                     quantité de mouvement
(E7)  h0_mix = ( h_m + w · h_s ) / ( 1 + w )              énergie totale (flux moteur + flux aspiré)
(E8)  h_mix  = h0_mix − u_mix² / 2                        enthalpie statique du mélange
(E9)  s_mix  = s(P_s, h_mix)                              entropie du mélange
```

E6 vient du bilan de quantité de mouvement `(ṁ_m + ṁ_s)·u_mix = η_mix·ṁ_m·u_1 + ṁ_s·u_s` avec u_s = 0,
d'où le facteur 1/(1+w). E7 est le bilan d'énergie totale (h_m est l'enthalpie d'arrêt du fluide moteur).

**Hypothèses propres à cette partie**
- **Pression constante** : P_mix = P_s sur toute la longueur du mélange (les efforts de pression sur
  les parois se compensent, la section s'adapte).
- **Adiabatique** et sans travail : E7 est une égalité exacte.
- Le mélange est **complet** à la fin de la section, avec un état uniforme.
- Les pertes de mélange (frottement, mélange imparfait) sont représentées par **un seul coefficient η_mix**
  appliqué à la quantité de mouvement. Elles apparaissent en conséquence comme une production d'entropie :
  l'énergie cinétique perdue réapparaît en enthalpie, puisque h0 est conservée.
- Garde de cohérence : si h_mix est inférieure à l'enthalpie du liquide saturé à P_s, l'état est non
  physique et le calcul renvoie le statut `infeasible`.

### 4.4 Diffuseur

**Entrées** : état de mélange (P_s, h_mix, s_mix), u_mix, rendement η_d.

**Calcul**

```
(E10) h_out,s = h_mix + η_d · u_mix² / 2                  enthalpie à l'état de recompression « idéale partielle »
(E11) P_out   : s( P_out , h_out,s ) = s_mix              pression de sortie (racine en P)
(E12) h_out   = h0_mix                                    enthalpie réelle de sortie (adiabatique, vitesse nulle)
```

**Interprétation.** η_d est la fraction de l'énergie cinétique convertie de manière réversible en
pression. Avec η_d = 1, le diffuseur est idéal. Avec η_d < 1, la pression atteinte est plus basse.
L'**enthalpie** de sortie est indépendante de η_d (h_out = h0_mix, E12) ; la **température** de
sortie n'est que quasi identique à celle du diffuseur idéal, car à enthalpie totale fixée elle
dépend de la pression atteinte — plus basse quand η_d < 1, d'où une entropie plus élevée.

**Hypothèses propres à cette partie**
- Adiabatique, permanent, vitesse de sortie négligée.
- La sortie est calculée par l'état (P_out, h0_mix) ; elle est **souvent surchauffée** (le condenseur doit
  donc désurchauffer) et peut être diphasique selon les conditions.
- Aucun choc explicite : l'effet d'un éventuel choc dans la chambre de mélange est absorbé dans η_mix et η_d.
- Numérique : E11 est résolue par une recherche de racine bornée utilisant uniquement l'entrée (P, H) de
  CoolProp, car l'entrée (H, S) est fragile en zone diphasique. Le bracket est `[P_s, P_m]` : si le
  résidu à `P_s` est quasi nul (≤ 1e-9 · max(1, |s_mix|)), `P_out = P_s` est renvoyée directement ;
  si le résidu en `P_m` est positif au-delà de la même tolérance, le calcul renvoie `infeasible`
  (« P_out would exceed the motive pressure; not physical for an adiabatic diffuser ») — un diffuseur
  adiabatique ne peut pas dépasser la pression d'arrêt motrice ; s'il est nul à la tolérance près
  (limite idéale : rendements à 1, w → 0), `P_out = P_m`. Bissection en ln(P), largeur tolérée
  1e-12, 200 itérations au plus.

---

## 5. Dimensionnement des sections (partie 5)

À partir d'un débit moteur ṁ_m donné et des états calculés ci-dessus.

```
(E13) G(P) = ρ(P, s_m) · √( 2 · ( h_m − h(P, s_m) ) )     flux massique le long de la détente isentropique
      G_max = max sur P de G(P)                            condition de blocage (col)
(E14) A_col = ṁ_m / G_max                                  section du col
(E15) A_1   = ṁ_m / ( ρ_1 · u_1 )                          section de sortie de tuyère (état réel)
(E16) A_mix = (1 + w) · ṁ_m / ( ρ_mix · u_mix ),   ρ_mix = ρ(P_s, h_mix)     section du mélange
```

**Hypothèses et limites**
- Le col est calculé sur la détente **isentropique** à l'équilibre homogène (le maximum de G est
  intérieur à l'intervalle de pression ; sinon le calcul renvoie le statut `infeasible`). Le maximum
  est cherché par un balayage de 200 points en ln(P), affiné par recherche en section dorée sur
  ln(P) entre les cellules voisines (tolérance 1e-12). Le rendement η_n n'est **pas**
  appliqué au flux au col (choix documenté, à discuter).
- Aucun **nombre de Mach** n'est défini : CoolProp ne fournit pas de vitesse du son diphasique fiable.
  On ne rapporte que des vitesses et des sections.
- Les sections sont des **conséquences** du point de calcul : elles ne contraignent pas w.

---

## 6. Fermeture du cycle (partie 6)

Dans chaque cycle, w est inconnu et déterminé par une condition de fermeture. La fonction
`P_out(w)` est calculée par les parties 1 à 4. Selon le cycle, la racine est cherchée de deux façons :

- **`ejector_expansion` et `ejector_boost`** : balayage en log w (40 points entre 10⁻³ et 10), chaque
  changement de signe entre deux points valides adjacents est affiné par bissection en ln w
  (tolérance relative ~1e-10, 200 itérations au plus). Les points invalides (point éjecteur non-ok,
  ou titre hors (0, 1) pour l'expansion) sont exclus et ne forment pas de bracket. Si plusieurs
  racines existent, elles sont comptées (`diagnostics["n_roots"]`) et celle de COP maximal est gardée.
- **`steam_jet_single`** : pas de balayage. On évalue `P_out` en w = 1e-4 ; si elle est déjà ≤ `P_cond`,
  il n'y a pas de racine. Sinon la borne haute est doublée depuis 0,5 jusqu'à 10 (`w_max`, borne de
  recherche documentée) jusqu'à `P_out < P_cond`, puis bissection en ln w (tolérance ~1e-10, 200
  itérations au plus). `P_out(w)` étant décroissante, les deux méthodes donnent la même racine.

| Cycle | Condition de fermeture | Équation |
|-------|------------------------|----------|
| `steam_jet_single` | La pression de sortie est la pression du condenseur | (E17) `P_out(w) = P_cond` |
| `ejector_boost` | La pression de sortie est la pression intermédiaire du compresseur | (E18) `P_out(w) = P_mid` |
| `ejector_expansion` | Le titre au séparateur est celui qu'impose le bouclage de masse | (E19) `x(P_out, h_out) = 1/(1+w)` |

#### Clés de `diagnostics` (unités)

Communes aux trois cycles éjecteur : `w_entrainment_ratio` (1), `nozzle_exit_velocity_m_per_s` (m/s),
`nozzle_exit_quality` (1, **omis** quand la sortie de tuyère est monophasique),
`mixing_velocity_m_per_s` (m/s), `ejector_discharge_pressure_Pa` (Pa), `throat_area_m2`,
`nozzle_exit_area_m2`, `mixing_area_m2` (m², au débit moteur du cycle — donc par kW seulement si
le duty vaut 1 kW), `nozzle_exit_to_throat_area_ratio`, `mixing_to_throat_area_ratio` (1),
`w_solver_iterations` (1, nombre d'itérations de bissection).

`ejector_expansion` ajoute : `separator_quality` (1), `discharge_to_evap_pressure_ratio` (1),
`pressure_lift_Pa` (Pa), `n_roots` (1), `ejector_suction_volume_flow_m3_per_s` (m³/s).
`ejector_boost` ajoute les mêmes clés de levée/nombre de racines, plus `cop_thermal` (1),
`heat_per_kW_cold` (1), `compressor_inlet_temperature_K` (K), `compressor_inlet_superheat_K` (K),
`compressor_power_W` et `pump_power_W` (W), `compressor_specific_work_J_per_kg` (J/kg).

Pour `ejector_expansion`, le débit de vapeur sortant du séparateur est égal au débit moteur
(il retourne au compresseur), et le débit de liquide est égal au débit aspiré ; d'où x_sep = 1/(1+w).
Le bilan d'énergie donne alors l'identité de contrôle `w = (h_g(P_d) − h_3) / (h_1 − h_f(P_d))`.

Si aucune racine n'existe dans l'intervalle, le cycle renvoie le statut `infeasible` avec la raison
(par exemple : pression du condenseur supérieure à la pression maximale de refoulement atteignable avec
cette vapeur motrice).

---

## 7. Exemple chiffré (calcul à la main avec les tables de vapeur)

> **Exemple chiffré, instantané daté, non généré.** Valeurs arrondies à la main (instantané du
> 2026-12-20), vérifiées depuis le code par `backend/tests/test_ejector_model_example.py` à la
> tolérance de 0,5 % près ; elles ne sont pas produites par un générateur.

Cas : vapeur motrice saturée à 120 °C, aspiration saturée à 5 °C, η_n = 0,9, η_mix = 0,95, η_d = 0,9,
w = 0,288 (valeur trouvée par le code pour P_cond = 45 °C). Valeurs arrondies, à confirmer.

| Étape | Calcul | Résultat |
|-------|--------|----------|
| États d'arrêt | h_m = 2 706 kJ/kg à 198,5 kPa ; h_s = 2 510 kJ/kg à 0,873 kPa | – |
| E1-E2 | s_m = 7,13 kJ/(kg·K) ; détente à 0,873 kPa : x_1s ≈ 0,788, h_1s ≈ 1 983 kJ/kg | chute isentropique ≈ 723 kJ/kg |
| E3-E4 | h_1 = 2 706 − 0,9 × 723 ≈ 2 055 kJ/kg ; u_1 = √(2 × 651 000) | **u_1 ≈ 1 141 m/s, x_1 ≈ 0,817** |
| E6 | u_mix = 0,95 × 1 141 / 1,288 | u_mix ≈ 842 m/s |
| E7 | h0_mix = (2 706 + 0,288 × 2 510) / 1,288 | ≈ 2 662 kJ/kg |
| E8 | h_mix = 2 662 − 842²/2 | ≈ 2 308 kJ/kg, soit x_mix ≈ 0,92 |
| E10 | h_out,s = 2 308 + 0,9 × 354 | ≈ 2 627 kJ/kg |
| E11 | P_out tel que s = s_mix ≈ 8,30 kJ/(kg·K) | **P_out ≈ 9,6 kPa** (cohérent avec P_cond à 45 °C) |
| E12 | h_out = 2 662 kJ/kg à 9,6 kPa | vapeur surchauffée, T ≈ 87 °C |
| E16 | A_mix = 1,288 × 1,498 g/s / (ρ_mix × 842) avec ρ_mix ≈ 0,0074 kg/m³ | ≈ 3,1 cm² par kW de froid |

Ces valeurs coïncident avec les sorties du code rapportées par l'agent (u_1 = 1 141 m/s, x_1 = 0,817,
température de sortie 86,7 °C, section de mélange 3,095 cm²/kW), ce qui confirme que les équations
ci-dessus décrivent bien ce qui est implémenté, au moins pour ce cas.

---

## 8. Hypothèses récapitulées par partie

| Partie | Pression | Thermique | Écoulement | Équilibre | Pertes (paramètre) |
|--------|----------|-----------|------------|-----------|--------------------|
| 1 Tuyère motrice | Sortie à P_s | Adiabatique | 1D, permanent, entrée à vitesse nulle | HEM | η_n (enthalpie) |
| 2 Aspiration | P_s, au repos | Adiabatique | u_s = 0 | HEM | aucune |
| 3 Mélange | **Constante** = P_s | Adiabatique, sans travail | 1D, mélange complet | HEM | η_mix (quantité de mouvement) |
| 4 Diffuseur | De P_s à P_out | Adiabatique | 1D, sortie à vitesse nulle | HEM | η_d (énergie cinétique) |
| 5 Sections | – | – | Col sur détente isentropique | HEM | η_n non appliqué au col |
| 6 Fermeture | Pression imposée par le cycle | – | Point de conception unique | – | – |

## 9. Limites connues du modèle

1. **HEM à des vitesses de 1 000 m/s et plus** : la condensation hors équilibre (retard de nucléation, choc
   de condensation) n'est pas représentée. Le titre et la vitesse de sortie de tuyère sont des valeurs
   d'équilibre, indicatives.
2. **Aspiration au repos** et mélange à pression constante : le modèle ne permet pas le blocage de
   l'écoulement secondaire, donc w peut dépasser ce qu'une chambre de mélange réelle laisserait passer.
3. **Rendements constants** : η_n, η_mix, η_d ne dépendent ni de la géométrie, ni du point de
   fonctionnement. Un seul point de conception, aucun comportement hors conception.
4. **Pas de Mach** en diphasique (aucune vitesse du son fiable dans CoolProp).
5. **Pas de choc** ni de longueur de mélange : la géométrie est une conséquence, pas une contrainte.
6. **Valeurs de rendement illustratives** : aucune n'est tirée de la littérature à ce stade.
7. Pour `ejector_expansion`, la détente d'un liquide saturé en HEM est discutable (liquide métastable,
   retard à l'ébullition) ; la section au col y est indicative seulement.

## 10. Points à vérifier dans le code (liste de contrôle pour l'agent)

1. η_n est-il défini sur les enthalpies comme en E3 ? (et pas sur les vitesses)
2. E6 : le rendement η_mix est-il bien appliqué à la quantité de mouvement avec u_s = 0 ?
3. E7 : h_m désigne-t-il bien l'enthalpie d'arrêt moteur (y compris avec surchauffe motrice) ?
4. E10-E11 : la recherche de P_out utilise-t-elle uniquement (P, H) et un intervalle borné ?
5. Garde sur h_mix < h_f(P_s) : statut `infeasible` avec la raison ?
6. E13 : le maximum de G est-il vérifié comme intérieur ? Quel statut sinon ?
7. η_n est-il appliqué au flux au col ? (la spécification dit non)
8. Bornes et tolérances de la recherche de w (40 points, 10⁻³ à 10, tolérance ~10⁻¹⁰, plafond d'itérations).
9. Clés de `diagnostics` utilisées pour les vitesses, titres et sections, et leurs unités.
10. Avertissement HEM : le texte exact `HEM assumed; non-equilibrium condensation not modeled` est
    présent dans chaque résultat `ok` de `steam_jet_single` et `ejector_boost`. Pour
    `ejector_expansion`, la variante `HEM assumed; non-equilibrium flashing not modeled` est utilisée
    (le fluide moteur y est un liquide qui se détend). Les résultats en échec (`infeasible`,
    `out_of_domain`) ne portent aucun de ces deux avertissements.

Pour chaque point : indiquer si le code est conforme, et sinon ce qu'il fait réellement, l'effet sur les résultats,
et proposer une correction **sans l'appliquer** avant ma décision.

## 11. Bibliographie à vérifier

Ces références sont données de mémoire et **ne doivent être citées ni dans les docstrings du code ni
dans d'autres documents tant qu'elles n'ont pas été vérifiées** (vérification en attente).

- Keenan, J. H. et Neumann, E. P. (1942) ; Keenan, Neumann et Lustwerk (1950), *Journal of Applied Mechanics* :
  modèles à section constante et à pression constante.
- Huang, B. J., Chang, J. M., Wang, C. P., Petrenko, V. A. (1999), « A 1-D analysis of ejector performance »,
  *International Journal of Refrigeration* : modèle 1D à pression constante, le plus proche de celui-ci.
- Munday, J. T. et Bagster, D. F. (1977) : théorie de la surface effective.
- Eames, I. W., Aphornratana, S., Haider, H. (1995) : réfrigérateur à jet de vapeur d'eau.
- Eames, I. W. (2002), *Applied Thermal Engineering* : conception à variation de quantité de mouvement constante.
- Chunnanond, K. et Aphornratana, S. (2004), *Renewable and Sustainable Energy Reviews* ; Besagni, G., Mereu, R.,
  Inzoli, F. (2016), *Renewable and Sustainable Energy Reviews* : revues générales.
- Banasiak, K. et Hafner, A. (2011), *International Journal of Thermal Sciences* : modèle diphasique d'éjecteur (CO₂).
