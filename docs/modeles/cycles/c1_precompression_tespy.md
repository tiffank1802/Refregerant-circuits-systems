# Pré-compression C1 en TESPy — Constat sur le test de seuils

## Statut

**Source non vérifiée — non un critère d'acceptation tant que la source n'est pas retrouvée.**

Le texte de directive d'origine de [RECOMMANDATION_TESPY.md](../../RECOMMANDATION_TESPY.md) (§5, section « Configuration C1 complète dans TESPy », lignes 172–183) est conservé inchangé.

Le test de seuils C1 mentionné dans cette directive (à 10/35 °C et rapport de pression d'éjecteur 1,3, battre le COP de référence 7,38 exigerait une efficacité d'éjecteur d'environ 0,65, et une efficacité de 0,30 donnerait un COP vers 6,07) **n'est pas reproduit par la variante V2** (`backend/r718_cycles/cycles_tespy/c1_return_pump.py`, `run_c1_return_pump_tespy`) avec liquide moteur saturé à 35 °C. La topologie V2 et les paramètres n'ont pas été modifiés pour chercher à atteindre 7,38 ou 6,07 ; les valeurs mesurées sont consignées ci-dessous telles quelles.

## Conditions mesurées

- Conditions : évaporation à 10 °C (`T_evap_K = 283,15 K`), condensation à 35 °C (`T_cond_K = 308,15 K`), `Q_evap_W = 1000 W`.
- Pressions de saturation : `p_evap = 1228,20 Pa`, `p_d = 1,3 × p_evap = 1596,66 Pa` (`T_sat(p_d) = 13,98 °C`), `p_cond = 5629,02 Pa`.
- Modèle d'éjecteur : `elbel_0d` (`Elbel0DEjector`).
- Paramètres de pompes et compresseur : `pump_pr = 1,05`, `pump_eta_s = 0,70`, `return_pump_eta_s = 0,70` (fixtures C1 `# TODO: verify source`), `eta_is = 0,75` (identique à la référence 7,38 ; valeurs également indiquées pour `eta_is = 0,70`).
- Effet frigorifique massique : `q_evap = h_ev_out(10 °C, x=1) - h_ev_in(p_evap, h_l(35 °C)) = 2 372 574,46 J/kg_evap`, identique entre le cycle simple et V2.

## Résultats mesurés à 10/35 °C et `p_d = 1,3 × p_evap`

| Cas | `eta_is` | Statut | `w` (1) | COP (1) | `P_comp` (W) | `P_mp` (W) | `P_rp` (W) | `Q_cond` (W) | Écart rel. masse | Écart rel. énergie | Excédent 2e loi (J/(kg K)) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cycle simple (référence) | 0,75 | ok | — | 7,380482 | 135,49 | 0 | 0 | 1135,49 | — | — | — |
| V2 Elbel `eta = 0,30` | 0,75 | ok | 0,02605321 | 3,846690 | 259,87 | 0,00654 | 0,0900 | 1259,96 | 0,00e+00 | 2,27e-16 | +7,556208 |
| V2 Elbel `eta = 0,65` | 0,75 | ok | 0,05644861 | 5,587192 | 178,94 | 0,00302 | 0,0415 | 1178,98 | 0,00e+00 | 6,84e-14 | +3,884724 |
| V2 Elbel `eta = 1,00` | 0,75 | ok | 0,08684402 | 6,464714 | 154,66 | 0,00196 | 0,0270 | 1154,69 | 0,00e+00 | 2,27e-16 | +0,213241 |

À `eta_is = 0,70` (fixtures C1c ; cycle simple de référence `COP = 6,888450`), V2 donne : `COP = 3,590333` à `eta = 0,30`, `5,214799` à `eta = 0,65` et `6,033808` à `eta = 1,00`. La variation de `pump_pr` de `1,0001` à `1,05` déplace le COP de moins de `1e-4` (à `eta_is = 0,75` et `eta = 1,00` : `6,464626` à `pump_pr = 1,0001` contre `6,464714` à `pump_pr = 1,05`).

**Vérification à `eta = 1,00`** : même à la borne supérieure du domaine Elbel (`eta = 1,00`), V2 avec liquide moteur saturé à 35 °C donne `COP = 6,464714` (à `eta_is = 0,75`), inférieur au cycle simple (`7,380482`).

## Décomposition énergétique par kg de débit évaporateur

Pour 1 kg de fluide évaporé (`m_evap = 1 kg`) à 10/35 °C et `eta_is = 0,75` :

| Grandeur (par kg de débit évaporateur) | Cycle simple (`eta_is=0,75`) | V2 Elbel `eta=0,30` (`eta_is=0,75`) | V2 Elbel `eta=0,65` (`eta_is=0,75`) | V2 Elbel `eta=1,00` (`eta_is=0,75`) |
|---|---:|---:|---:|---:|
| Effet frigorifique `q_evap` (J/kg_evap) | 2 372 574,46 | 2 372 574,46 | 2 372 574,46 | 2 372 574,46 |
| Débit liquide moteur `m_pri / m_evap` (kg/kg_evap) | 0 | 38,382993 | 17,715227 | 11,514898 |
| Débit liquide repompé `m_liq / m_evap` (kg/kg_evap) | 0 | 37,018201 | 17,086908 | 11,107520 |
| **Débit massique au compresseur `m_comp / m_evap`** (kg/kg_evap) | **1,000000** | **2,364792** | **1,628320** | **1,407378** |
| **Vapeur issue du moteur (flash)** `(m_pri - m_liq) / m_evap` (kg/kg_evap) | **0,000000** | **1,364792** | **0,628320** | **0,407378** |
| Travail massique compresseur `h_dis - h_suc` (J/kg_comp) | 321 466,07 | 260 722,50 | 260 722,50 | 260 722,50 |
| Température de refoulement `T_dis` (°C) | 179,80 | 152,01 | 152,01 | 152,01 |
| **Travail compresseur `W_comp / m_evap`** (J/kg_evap) | **321 466,07** | **616 554,38** | **424 539,53** | **366 935,08** |
| — part vapeur évaporateur (`1 × w_comp`) (J/kg_evap) | 321 466,07 | 260 722,50 | 260 722,50 | 260 722,50 |
| — part vapeur motrice (`m_flash × w_comp`) (J/kg_evap) | 0,00 | 355 831,88 | 163 817,04 | 106 212,58 |
| Travail pompe motrice `W_mp / m_evap` (J/kg_evap) | 0,00 | 15,53 | 7,17 | 4,66 |
| Travail pompe de retour `W_rp / m_evap` (J/kg_evap) | 0,00 | 213,41 | 98,51 | 64,04 |
| **Travail électrique total `W_tot / m_evap`** (J/kg_evap) | **321 466,07** | **616 783,32** | **424 645,21** | **367 003,77** |
| **COP `q_evap / (W_tot / m_evap)`** | **7,380482** | **3,846690** | **5,587192** | **6,464714** |

### Lecture physique de l'écart

1. La pré-compression de `p_evap` (1228,20 Pa) à `p_d = 1,3 × p_evap` (1596,66 Pa) abaisse le travail spécifique du compresseur par kg de vapeur aspirée (`260 722,50 J/kg_comp` contre `321 466,07 J/kg_comp` en cycle simple).
2. Toutefois, avec un liquide moteur saturé sortant du condenseur à 35 °C (`h_pri = 146 634,26 J/kg`), le débit moteur requis par l'entraînement faible (`w = 0,02605` à `eta = 0,30`, `0,05645` à `eta = 0,65`, `0,08684` à `eta = 1,00`) est élevé (`38,38` à `11,51 kg/kg_evap`). En se détendant jusqu'à `p_d` où l'enthalpie du liquide saturé vaut `h_l(p_d) = 58 698,07 J/kg`, le flux moteur cède `87 936,20 J/kg_pri` et génère une vaporisation (flash motrice) de `1,364792 kg/kg_evap` à `eta = 0,30`, `0,628320 kg/kg_evap` à `eta = 0,65` et `0,407378 kg/kg_evap` à `eta = 1,00`.
3. Le compresseur doit donc aspirer `2,364792`, `1,628320` ou `1,407378 kg/kg_evap` au lieu de `1,000000 kg/kg_evap`, ce qui porte le travail compresseur par kg de froid produit à `1,918×`, `1,321×` ou `1,141×` celui du cycle simple.

## Références

- [RECOMMANDATION_TESPY.md](../../RECOMMANDATION_TESPY.md) (§5, section « Configuration C1 complète dans TESPy », lignes 172–183 — texte d'origine conservé inchangé).
- [c1_return_pump.py](../../reference/python/r718_cycles.cycles_tespy.c1_return_pump.md) (variante V2 implémentée en C1c).
- [validation.md](../../validation.md) (suivi de l'état de validation).
- `tests/test_tespy_c1_v2.py` (contrôles des bilans à `1e-6`, du COP et de la seconde loi).
