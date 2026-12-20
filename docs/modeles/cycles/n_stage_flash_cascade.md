# N-stage compression, flash-tank cascade

N-stage compression with a direct-contact flash tank between every pair of stages. State points 1..4N contiguous with stable role ids (see module docstring).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| eta_is | dimensionless | requis | [0, 1] | Constant isentropic efficiency of all stages. Required. # TODO: verify source |
| n_stages | count | requis | ≥ 1 | Number of compression stages (integer >= 1). Intermediate pressures default to equal ratios; override with all of P_int_1_Pa..P_int_{N-1}_Pa. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| n_stages | 3 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / compressor-1 suction |
| 2 | comp1_discharge | compressor-1 discharge / flash-tank 1 inlet |
| 3 | cond_outlet | condenser outlet / expansion inlet |
| 4 | tank2_inlet | flash of condenser liquid to P_2 / tank 2 inlet |
| 5 | tank2_liquid_out | flash-tank 2 liquid outlet |
| 6 | tank2_vapor_out | flash-tank 2 vapor outlet / compressor 3 suction |
| 7 | comp3_discharge | compressor 3 discharge / condenser inlet |
| 8 | tank1_inlet | flash of tank 2 liquid to P_1 / tank 1 inlet |
| 9 | tank1_liquid_out | flash-tank 1 liquid outlet |
| 10 | tank1_vapor_out | flash-tank 1 vapor outlet / compressor 2 suction |
| 11 | comp2_discharge | compressor 2 discharge / flash-tank 1 inlet |
| 12 | evap_inlet | flash of tank 1 liquid to P_evap / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator"]
    compressor_1["Compressor 1"]
    compressor_2["Compressor 2"]
    compressor_3["Compressor 3"]
    flash_tank_1[["Flash tank 1"]]
    flash_tank_2[["Flash tank 2"]]
    condenser["Condenser"]
    heat_sink(("Heat sink"))
    load(("Cooling load"))
    expansion_valve_from_condenser["Expansion valve (from condenser)"]
    expansion_valve_from_tank2["Expansion valve (tank 2)"]
    expansion_valve_from_tank1["Expansion valve (to evaporator)"]
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_comp_2_W| compressor_2
    power_source -.->|W_comp_3_W| compressor_3
    evaporator -->|evap_outlet| compressor_1
    compressor_1 -->|comp1_discharge| flash_tank_1
    condenser -->|cond_outlet| expansion_valve_from_condenser
    expansion_valve_from_condenser -->|tank2_inlet| flash_tank_2
    flash_tank_2 -->|tank2_vapor_out| compressor_3
    flash_tank_2 -->|tank2_liquid_out| expansion_valve_from_tank2
    expansion_valve_from_tank2 -->|tank1_inlet| flash_tank_1
    compressor_3 -->|comp3_discharge| condenser
    flash_tank_1 -->|tank1_vapor_out| compressor_2
    flash_tank_1 -->|tank1_liquid_out| expansion_valve_from_tank1
    expansion_valve_from_tank1 -->|evap_inlet| evaporator
    compressor_2 -->|comp2_discharge| flash_tank_2
```
<!-- GENERATED:end -->
