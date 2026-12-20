# Deux étages à échangeur intermédiaire fermé

> Two-stage compression; stage-1 discharge cooled at constant P_int to T_int_out_K in a heat exchanger rejecting heat to an external sink. State points 1..6 contiguous (see module docstring).

Principe : après le premier compresseur, la vapeur est refroidie à pression constante dans un échangeur dont la chaleur part vers un puits externe, puis le second compresseur la comprime jusqu'au condenseur. Un seul débit massique `m` traverse la boucle.

Bilans (docstring du module) : `Q_evap = m·(h1 − h6)` ; `W = m·(h2 − h1) + m·(h4 − h3)` ; duty d'échangeur `Q_int = m·(h2 − h3)` ; `Q_cond = m·(h4 − h5)` ; bilan `Q_cond = Q_evap + W − Q_int`. Contrainte de l'échangeur : `Tsat(P_int) <= T_int_out_K <= T2` (à la tolérance de saturation près) ; l'égalité avec `T2` est la limite sans refroidissement intermédiaire (duty nul).

Les valeurs des points d'état ne sont pas reproduites ici : elles dépendent des conditions et sont produites par l'API.

Le rendement isentropique `eta_is` doit appartenir à ]0, 1] : le cycle refuse 0, alors que la borne du registre est fermée ([0, 1]).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| compressor_model | count | 0 | [0, 0] | Selected compressor model index (0 = constant isentropic efficiency). |
| eta_is | dimensionless | requis | [0, 1] | Compressor constant isentropic efficiency. Required. # TODO: verify source |
| P_int_Pa | Pa | requis | - | Intermediate pressure; must lie strictly between the saturation pressures at T_evap and T_cond. Required. |
| T_int_out_K | K | requis | - | Intercooler outlet temperature: >= Tsat(P_int) and <= stage-1 discharge temperature. Required. |
| T_sink_K | K | requis | - | Optional external heat-sink temperature; a warning is reported if T_int_out_K is colder than the sink. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| P_int_Pa | 2893.5 |
| T_int_out_K | 303.926 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, pression intermédiaire géométrique, T_int_out_K = Tsat(P_2) + 0.5 K.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / compressor-1 suction |
| 2 | comp1_discharge | compressor-1 discharge / intercooler inlet |
| 3 | intercooler1_outlet | intercooler-1 outlet / compressor-2 suction |
| 4 | comp2_discharge | compressor-2 discharge / condenser inlet |
| 5 | cond_outlet | condenser outlet / expansion inlet |
| 6 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    evaporator["Evaporator"]
    compressor_1["Compressor 1"]
    intercooler_1[["Intercooler 1"]]
    compressor_2["Compressor 2"]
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
    compressor_2 -->|comp2_discharge| condenser
    condenser -->|cond_outlet| expansion_valve
    expansion_valve -->|evap_inlet| evaporator
    intercooler_1 -.->|Q_int_1_W| heat_sink
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_comp_2_W| compressor_2
```
<!-- GENERATED:end -->
