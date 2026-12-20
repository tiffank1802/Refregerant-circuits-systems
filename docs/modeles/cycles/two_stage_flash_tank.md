# Deux étages à ballon flash ouvert

> Two-stage compression; stage-1 discharge desuperheated by direct contact with throttled condenser liquid in a flash tank at P_int. State points 1..8 contiguous (see module docstring).

Principe : le refoulement du premier compresseur est désurchauffé par contact direct dans un ballon flash à la pression intermédiaire, alimenté par le liquide condensé détendu ; la vapeur du ballon alimente le second compresseur, le liquide va à l'évaporateur.

Bilans (docstring du module ; `m1` = débit évaporateur/compresseur 1, `m3` = débit compresseur 2/condenseur) : bilan du ballon `m3·h4 + m1·h2 = m3·h6 + m1·h5` avec `h4 = h3`, d'où `m3 = m1·(h2 − h5)/(h6 − h4)` ; `Q_evap = m1·(h1 − h8)` avec `h8 = h5` ; `W = m1·(h2 − h1) + m3·(h7 − h6)` ; `Q_cond = m3·(h7 − h3) = Q_evap + W`.

Les valeurs des points d'état ne sont pas reproduites ici : elles dépendent des conditions et sont produites par l'API.

Le rendement isentropique `eta_is` doit appartenir à ]0, 1] : le cycle refuse 0, alors que la borne du registre est fermée ([0, 1]).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| compressor_model | count | 0 | [0, 0] | Selected compressor model index (0 = constant isentropic efficiency). |
| eta_is | dimensionless | requis | [0, 1] | Compressor constant isentropic efficiency. Required. # TODO: verify source |
| P_int_Pa | Pa | requis | - | Intermediate (flash-tank) pressure; must lie strictly between the saturation pressures at T_evap and T_cond. Required. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| P_int_Pa | 2893.5 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, pression intermédiaire géométrique.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / compressor-1 suction |
| 2 | comp1_discharge | compressor-1 discharge / flash-tank 1 inlet |
| 3 | cond_outlet | condenser outlet / expansion inlet |
| 4 | tank1_inlet | flash of condenser liquid to P_int / flash-tank 1 inlet |
| 5 | tank1_liquid_out | flash-tank 1 liquid outlet |
| 6 | tank1_vapor_out | flash-tank 1 vapor outlet / compressor-2 suction |
| 7 | comp2_discharge | compressor-2 discharge / condenser inlet |
| 8 | evap_inlet | flash of tank 1 liquid to P_evap / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator"]
    compressor_1["Compressor 1"]
    flash_tank_1[["Flash tank 1"]]
    compressor_2["Compressor 2"]
    condenser["Condenser"]
    expansion_valve_1["Expansion valve (to tank)"]
    expansion_valve_2["Expansion valve (to evaporator)"]
    load(("Cooling load"))
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    evaporator -->|evap_outlet| compressor_1
    compressor_1 -->|comp1_discharge| flash_tank_1
    condenser -->|cond_outlet| expansion_valve_1
    expansion_valve_1 -->|tank1_inlet| flash_tank_1
    flash_tank_1 -->|tank1_vapor_out| compressor_2
    flash_tank_1 -->|tank1_liquid_out| expansion_valve_2
    expansion_valve_2 -->|evap_inlet| evaporator
    compressor_2 -->|comp2_discharge| condenser
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_comp_2_W| compressor_2
```
<!-- GENERATED:end -->
