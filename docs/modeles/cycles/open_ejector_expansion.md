# Open cycle with ejector expansion (SERENADE fig. 13)

Open direct-contact R718 cycle with an ejector replacing the condensate expansion valve. Reports COP cycle and COP machine.

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| compressor_model | count | 0 | [0, 0] | Selected compressor model index (0 = constant isentropic efficiency). |
| eta_is | dimensionless | requis | [0, 1] | Compressor constant isentropic efficiency. Required. # TODO: verify source |
| ejector_model | count | 0 | [0, 0] | Selected ejector model index (0 = HEM 1D constant-pressure mixing). |
| eta_nozzle | dimensionless | requis | [0, 1] | Ejector motive nozzle efficiency. Required. # TODO: verify source |
| eta_mix | dimensionless | requis | [0, 1] | Ejector mixing efficiency. Required. # TODO: verify source |
| eta_diffuser | dimensionless | requis | [0, 1] | Ejector diffuser efficiency. Required. # TODO: verify source |
| T_cold_return_K | K | requis | - | Cold water loop return temperature from cooling load (> T_evap). Required. |
| T_hot_return_K | K | requis | - | Hot water loop return temperature from heat sink (< T_cond). Required. |
| P_cold_loop_Pa | Pa | requis | - | Cold water loop operating pressure (> P_evap). Required. # TODO: verify source |
| P_hot_loop_Pa | Pa | requis | - | Hot water loop operating pressure (> P_cond). Required. # TODO: verify source |
| eta_pump_cold | dimensionless | requis | [0, 1] | Cold water loop pump efficiency. Required. # TODO: verify source |
| eta_pump_hot | dimensionless | requis | [0, 1] | Hot water loop pump efficiency. Required. # TODO: verify source |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| eta_nozzle | 0.9 |
| eta_mix | 0.95 |
| eta_diffuser | 0.9 |
| T_cold_return_K | 283.15 |
| T_hot_return_K | 310.15 |
| P_cold_loop_Pa | 101325 |
| P_hot_loop_Pa | 101325 |
| eta_pump_cold | 0.35 |
| eta_pump_hot | 0.35 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator vapor outlet / ejector suction |
| 2 | comp1_discharge | compressor discharge / condenser inlet |
| 3 | evap_liquid_out | evaporator liquid outlet / cold pump suction |
| 4 | cold_pump_outlet | cold pump outlet / cooling load inlet |
| 5 | cold_load_outlet | cooling load outlet / cold valve inlet |
| 6 | evap_inlet | cold valve outlet / evaporator spray inlet |
| 7 | cond_outlet | condenser liquid outlet (hot pump & ejector motive) |
| 8 | hot_pump_outlet | hot pump outlet / heat sink inlet |
| 9 | hot_sink_outlet | heat sink outlet / hot valve inlet |
| 10 | cond_inlet | hot valve outlet / condenser spray inlet |
| 11 | nozzle_exit | motive nozzle exit |
| 12 | mixing_section | mixing section |
| 13 | ejector_outlet | ejector outlet / sep inlet |
| 14 | sep_vapor_out | sep vapor outlet / compressor suction |
| 15 | sep_liquid_out | sep liquid outlet / evaporator return |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator vessel"]
    ejector["Expansion ejector"]
    separator[["Separator"]]
    compressor_1["Compressor 1"]
    condenser["Condenser vessel"]
    pump_cold["Cold loop pump"]
    valve_cold["Cold loop valve"]
    pump_hot["Hot loop pump"]
    valve_hot["Hot loop valve"]
    load(("Cooling load"))
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    evaporator -->|evap_outlet| ejector
    condenser -->|cond_outlet| ejector
    ejector -->|ejector_outlet| separator
    separator -->|sep_vapor_out| compressor_1
    separator -->|sep_liquid_out| evaporator
    compressor_1 -->|comp1_discharge| condenser
    evaporator -->|evap_liquid_out| pump_cold
    pump_cold -->|cold_load_outlet| valve_cold
    valve_cold -->|evap_inlet| evaporator
    condenser -->|cond_outlet| pump_hot
    pump_hot -->|hot_sink_outlet| valve_hot
    valve_hot -->|cond_inlet| condenser
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_pump_1_W| pump_cold
    power_source -.->|W_pump_2_W| pump_hot
```
<!-- GENERATED:end -->
