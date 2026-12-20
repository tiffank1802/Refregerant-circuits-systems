# Cycle à compression simple

> Single-stage compression, saturated vapour evaporator outlet, saturated liquid condenser outlet, isenthalpic expansion.

Principe : le fluide s'évapore à basse pression, est comprimé en une étape, condensé, puis détendu isenthalpiquement jusqu'à l'évaporateur. Boucle : 1 → compresseur → 2 → condenseur → 3 → détendeur → 4 → évaporateur → 1.

Bilans (docstring du module) : `m = Q_evap/(h1 − h4)` [kg/s] ; `W = m·(h2 − h1)` [W] ; `COP = Q_evap/W` ; débit volumique aspiré `m/ρ1` [m3/s] ; rapport de pression `P_cond/P_evap` (pressions de saturation). Cycle électrique : `thermal_input_power_W = 0`.

Les valeurs des points d'état ne sont pas reproduites ici : elles dépendent des conditions et sont produites par l'API.

Le rendement isentropique `eta_is` doit appartenir à ]0, 1] : le cycle refuse 0, alors que la borne du registre est fermée ([0, 1]).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| compressor_model | count | 0 | [0, 0] | Selected compressor model index (0 = constant isentropic efficiency). |
| eta_is | dimensionless | requis | [0, 1] | Compressor constant isentropic efficiency. Required. # TODO: verify source |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | compressor suction / evaporator outlet |
| 2 | comp1_discharge | compressor discharge / condenser inlet |
| 3 | cond_outlet | condenser outlet / expansion inlet |
| 4 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator"]
    compressor_1["Compressor 1"]
    condenser["Condenser"]
    expansion_valve["Expansion valve"]
    load(("Cooling load"))
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    evaporator -->|evap_outlet| compressor_1
    compressor_1 -->|comp1_discharge| condenser
    condenser -->|cond_outlet| expansion_valve
    expansion_valve -->|evap_inlet| evaporator
    power_source -.->|W_comp_1_W| compressor_1
```
<!-- GENERATED:end -->
