# Open cycle with evap ejector + 2-stage intercooler (SERENADE fig. 12)

SERENADE retained configuration (fig. 12): evaporator-side two-phase ejector pre-compressing sep2 vapor to sep1, followed by two-stage compression with closed intercooler to the direct-contact condenser. Reports COP cycle and COP machine.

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
| P_int_Pa | Pa | requis | - | Intermediate pressure between ejector sep1 (P_d) and P_cond. Required. |
| T_int_out_K | K | requis | - | Intercooler outlet temperature in [Tsat(P_int), T10]. Required. |
| T_sink_K | K | requis | - | Optional external heat-sink temperature; a warning is reported if T_int_out_K is colder than the sink. |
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
| P_int_Pa | 2893.5 |
| T_int_out_K | 303.926 |
| T_cold_return_K | 283.15 |
| T_hot_return_K | 310.15 |
| P_cold_loop_Pa | 101325 |
| P_hot_loop_Pa | 101325 |
| eta_pump_cold | 0.35 |
| eta_pump_hot | 0.35 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, pression intermédiaire géométrique, T_int_out_K = Tsat(P_2) + 0.5 K.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | sep2 vapor outlet / ejector suction |
| 2 | comp2_discharge | stage 2 compressor discharge / condenser inlet |
| 3 | evap_liquid_out | sep2 liquid outlet / cold pump suction |
| 4 | cold_pump_outlet | cold pump outlet / cooling load inlet |
| 5 | cold_load_outlet | cooling load outlet / ejector motive inlet |
| 6 | nozzle_exit | ejector motive nozzle exit |
| 7 | mixing_section | ejector mixing section |
| 8 | ejector_outlet | ejector diffuser outlet / sep1 inlet |
| 9 | sep1_vapor_out | sep1 vapor outlet / stage 1 compressor suction |
| 10 | comp1_discharge | stage 1 compressor discharge / intercooler inlet |
| 11 | intercooler1_outlet | intercooler outlet / stage 2 compressor suction |
| 12 | sep1_liquid_out | sep1 liquid outlet / eV2 inlet |
| 13 | sep1_return_inlet | eV2 outlet / sep2 liquid return |
| 14 | cond_outlet | condenser liquid outlet (hot pump & eV1 split) |
| 15 | hot_pump_outlet | hot pump outlet / heat sink inlet |
| 16 | hot_sink_outlet | heat sink outlet / hot valve inlet |
| 17 | cond_inlet | hot valve outlet / condenser spray inlet |
| 18 | makeup_inlet | eV1 condensate makeup outlet / sep2 inlet |

## Schéma du circuit

```mermaid
flowchart LR
    sep2[["Evaporator sep2"]]
    pump_cold["Cold loop pump"]
    evaporator["Cold load (evap)"]
    ejector["Evap ejector"]
    sep1[["Ejector sep1"]]
    valve_sep1["Sep1 valve (eV2)"]
    compressor_1["Compressor 1"]
    intercooler_1[["Intercooler 1"]]
    compressor_2["Compressor 2"]
    condenser["Condenser vessel"]
    valve_makeup["Condensate valve (eV1)"]
    pump_hot["Hot loop pump"]
    valve_hot["Hot loop valve"]
    load(("Cooling load"))
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    intercooler_1 -.->|Q_int_1_W| heat_sink
    sep2 -->|evap_liquid_out| pump_cold
    pump_cold -->|cold_pump_outlet| evaporator
    evaporator -->|cold_load_outlet| ejector
    sep2 -->|evap_outlet| ejector
    ejector -->|ejector_outlet| sep1
    sep1 -->|sep1_vapor_out| compressor_1
    sep1 -->|sep1_liquid_out| valve_sep1
    valve_sep1 -->|sep1_return_inlet| sep2
    compressor_1 -->|comp1_discharge| intercooler_1
    intercooler_1 -->|intercooler1_outlet| compressor_2
    compressor_2 -->|comp2_discharge| condenser
    condenser -->|cond_outlet| valve_makeup
    valve_makeup -->|makeup_inlet| sep2
    condenser -->|cond_outlet| pump_hot
    pump_hot -->|hot_sink_outlet| valve_hot
    valve_hot -->|cond_inlet| condenser
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_comp_2_W| compressor_2
    power_source -.->|W_pump_1_W| pump_cold
    power_source -.->|W_pump_2_W| pump_hot
```
<!-- GENERATED:end -->
