# Ejector boost hybrid (compressor + ejector)

Generator-driven ejector raises evaporator vapour to P_mid; a compressor takes the mixed stream to P_cond. COP counts electric power only (cop_basis='hybrid'). State points 1..9 with stable role ids (see module docstring).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| eta_is | dimensionless | requis | [0, 1] | Compressor isentropic efficiency. Required. # TODO: verify source |
| eta_nozzle | dimensionless | requis | [0, 1] | Ejector motive nozzle efficiency. Required. # TODO: verify source |
| eta_mix | dimensionless | requis | [0, 1] | Ejector mixing efficiency. Required. # TODO: verify source |
| eta_diffuser | dimensionless | requis | [0, 1] | Ejector diffuser efficiency. Required. # TODO: verify source |
| eta_pump | dimensionless | requis | [0, 1] | Condensate pump efficiency. Required. # TODO: verify source |
| T_gen_K | K | requis | - | Generator (motive vapour saturation) temperature. Required. |
| P_mid_Pa | Pa | requis | - | Compressor suction (ejector discharge) pressure; strictly between P_evap and P_cond. Required. |
| motive_superheat_K | K | 0 | ≥ 0 | Motive superheat above saturation at T_gen; 0 (default) means saturated. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| eta_nozzle | 0.9 |
| eta_mix | 0.95 |
| eta_diffuser | 0.9 |
| eta_pump | 0.7 |
| T_gen_K | 393.15 |
| P_mid_Pa | 2893.5 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, T_gen = 120 °C, pression intermédiaire géométrique.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / ejector suction |
| 2 | gen_outlet | generator outlet / motive nozzle inlet |
| 3 | nozzle_exit | motive nozzle exit |
| 4 | mixing_section | mixing section (constant-pressure mixing) |
| 5 | ejector_outlet | ejector outlet / compressor inlet |
| 6 | comp_discharge | compressor discharge / condenser inlet |
| 7 | cond_outlet | condenser outlet (splits to pump and valve) |
| 8 | pump_outlet | pump outlet / generator inlet |
| 9 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    load(("Cooling load"))
    evaporator["Evaporator"]
    ejector["Ejector"]
    compressor_1["Compressor"]
    condenser["Condenser"]
    heat_sink(("Heat sink"))
    generator["Generator"]
    pump["Pump"]
    expansion_valve["Expansion valve"]
    heat_source(("Heat source"))
    power_source(("Electric supply"))
    evaporator -->|evap_outlet| ejector
    generator -->|gen_outlet| ejector
    ejector -->|ejector_outlet| compressor_1
    compressor_1 -->|comp_discharge| condenser
    condenser -->|cond_outlet| pump
    condenser -->|cond_outlet| expansion_valve
    pump -->|pump_outlet| generator
    expansion_valve -->|evap_inlet| evaporator
    load -.->|Q_evap_W| evaporator
    heat_source -.->|Q_gen_W| generator
    condenser -.->|Q_cond_W| heat_sink
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_pump_W| pump
```
<!-- GENERATED:end -->
