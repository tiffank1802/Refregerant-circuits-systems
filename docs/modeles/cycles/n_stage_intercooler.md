# N-stage compression, intercooler cascade

N-stage compression with a closed intercooler after every stage except the last, single mass flow. State points 1..2N+2 contiguous with stable role ids (see module docstring).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| eta_is | dimensionless | requis | [0, 1] | Constant isentropic efficiency of all stages. Required. # TODO: verify source |
| n_stages | count | requis | ≥ 1 | Number of compression stages (integer >= 1). Intermediate pressures default to equal ratios; override with all of P_int_1_Pa..P_int_{N-1}_Pa. T_int_out_K is ignored when n_stages = 1. |
| T_int_out_K | K | requis | - | Outlet temperature of every intercooler: >= Tsat(P_k) and <= stage discharge temperature per stage. Required; ignored when n_stages = 1. |
| T_sink_K | K | requis | - | Optional external heat-sink temperature; a warning is reported if T_int_out_K is colder than the sink. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| n_stages | 3 |
| T_int_out_K | 303.926 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, T_int_out_K = Tsat(P_2) + 0.5 K.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / compressor-1 suction |
| 2 | comp1_discharge | compressor-1 discharge / intercooler-1 inlet |
| 3 | intercooler1_outlet | intercooler-1 outlet / compressor-2 suction |
| 4 | comp2_discharge | compressor-2 discharge / intercooler-2 inlet |
| 5 | intercooler2_outlet | intercooler-2 outlet / compressor-3 suction |
| 6 | comp3_discharge | compressor-3 discharge / condenser inlet |
| 7 | cond_outlet | condenser outlet / expansion inlet |
| 8 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator"]
    compressor_1["Compressor 1"]
    intercooler_1[["Intercooler 1"]]
    compressor_2["Compressor 2"]
    intercooler_2[["Intercooler 2"]]
    compressor_3["Compressor 3"]
    condenser["Condenser"]
    expansion_valve["Expansion valve"]
    load(("Cooling load"))
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    evaporator -->|evap_outlet| compressor_1
    compressor_1 -->|comp1_discharge| intercooler_1
    intercooler_1 -->|intercooler1_outlet| compressor_2
    intercooler_1 -.->|Q_int_1_W| heat_sink
    compressor_2 -->|comp2_discharge| intercooler_2
    intercooler_2 -->|intercooler2_outlet| compressor_3
    intercooler_2 -.->|Q_int_2_W| heat_sink
    compressor_3 -->|comp3_discharge| condenser
    condenser -->|cond_outlet| expansion_valve
    expansion_valve -->|evap_inlet| evaporator
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_comp_2_W| compressor_2
    power_source -.->|W_comp_3_W| compressor_3
```
<!-- GENERATED:end -->
