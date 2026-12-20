# Cycle thermique à jet de vapeur

> Thermally driven single-ejector cycle: generator motive vapour entrains evaporator vapour (HEM ejector model), discharge to the condenser; condensate splits between pump-to-generator and expansion valve. State points 1..8 with stable role ids (see module docstring).

Principe : la vapeur motrice du générateur entraîne la vapeur de l'évaporateur dans l'éjecteur, qui refoule au condenseur ; le condensat se divise entre la pompe vers le générateur et le détendeur vers l'évaporateur. Le modèle d'éjecteur est celui de `ejector_model.md` (E1)–(E16), la fermeture (E17).

Bilans (docstring du module) : `Q_evap = m_s·(h3 − h6)` (duty donné) ; `Q_gen = m_m·(h1 − h7)` ; `Q_cond = (m_m + m_s)·(h5 − h6)` ; bilan `Q_evap + Q_gen + W_pompe = Q_cond`. `COP` thermique = `Q_evap/Q_gen` (`cop_basis="thermal"`, non comparable aux COP électriques) ; les scalaires éjecteur sont dans `diagnostics`.

Les valeurs des points d'état ne sont pas reproduites ici : elles dépendent des conditions et sont produites par l'API.

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| T_gen_K | K | requis | - | Generator (motive vapour saturation) temperature. Required. |
| ejector_model | count | 0 | [0, 0] | Selected ejector model index (0 = HEM 1D constant-pressure mixing). |
| eta_nozzle | dimensionless | requis | [0, 1] | Ejector motive nozzle efficiency. Required. # TODO: verify source |
| eta_mix | dimensionless | requis | [0, 1] | Ejector mixing efficiency. Required. # TODO: verify source |
| eta_diffuser | dimensionless | requis | [0, 1] | Ejector diffuser efficiency. Required. # TODO: verify source |
| eta_pump | dimensionless | requis | [0, 1] | Condensate pump efficiency. Required. # TODO: verify source |
| motive_superheat_K | K | 0 | ≥ 0 | Superheat of motive vapour above saturation at T_gen; 0 (default) means saturated vapour. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| T_gen_K | 393.15 |
| eta_nozzle | 0.9 |
| eta_mix | 0.95 |
| eta_diffuser | 0.9 |
| eta_pump | 0.7 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, T_gen = 120 °C.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | generator_outlet | generator outlet / motive nozzle inlet |
| 2 | nozzle_exit | motive nozzle exit |
| 3 | evap_outlet | evaporator outlet / ejector suction |
| 4 | mixing_section | mixing section (constant-pressure mixing) |
| 5 | ejector_outlet | ejector outlet / condenser inlet |
| 6 | cond_outlet | condenser outlet (splits to pump and valve) |
| 7 | pump_outlet | pump outlet / generator inlet |
| 8 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    load(("Cooling load"))
    evaporator["Evaporator"]
    ejector["Steam-jet ejector"]
    condenser["Condenser"]
    heat_sink(("Heat sink"))
    generator["Generator"]
    pump["Pump"]
    expansion_valve["Expansion valve"]
    heat_source(("Heat source"))
    power_source(("Electric supply"))
    generator -->|generator_outlet| ejector
    evaporator -->|evap_outlet| ejector
    ejector -->|ejector_outlet| condenser
    condenser -->|cond_outlet| pump
    condenser -->|cond_outlet| expansion_valve
    pump -->|pump_outlet| generator
    expansion_valve -->|evap_inlet| evaporator
    load -.->|Q_evap_W| evaporator
    heat_source -.->|Q_gen_W| generator
    condenser -.->|Q_cond_W| heat_sink
    power_source -.->|W_pump_W| pump
```
<!-- GENERATED:end -->
