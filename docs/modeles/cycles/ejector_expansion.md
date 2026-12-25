# Cycle à expansion par éjecteur

> Condenser liquid expands through an ejector nozzle, entrains evaporator vapour, and the two-phase mixture is separated at the lifted pressure P_d; vapour is compressed to the condenser. State points 1..9 with stable role ids (see module docstring).

Principe : le liquide saturé du condenseur se détend dans la tuyère de l'éjecteur comme débit moteur, entraîne la vapeur de l'évaporateur, et le diffuseur élève la pression jusqu'à celle du séparateur `P_d` ; la vapeur du séparateur est comprimée jusqu'au condenseur, le liquide est détendu vers l'évaporateur. Modèle d'éjecteur : `ejector_model.md` §6 (E19).

Bilans (docstring du module) : `Q_evap = m_s·(h1 − h8)` (avec `h9 = h8`) ; `W = m_m·(h2 − h7)` ; `Q_cond = m_m·(h2 − h3)` ; bilan `Q_cond = Q_evap + W`. `COP` électrique = `Q_evap/W`. Fermeture : le titre au séparateur doit égaler `1/(1+w)` ; les points non-ok ou de titre hors (0, 1) sont exclus, jamais interpolés.

Les valeurs des points d'état ne sont pas reproduites ici : elles dépendent des conditions et sont produites par l'API.

Le rendement isentropique `eta_is` doit appartenir à ]0, 1] : le cycle refuse 0, alors que la borne du registre est fermée ([0, 1]).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| compressor_model | count | 0 | [0, 0] | Selected compressor model index (0 = constant isentropic efficiency). |
| eta_is | dimensionless | requis | [0, 1] | Compressor constant isentropic efficiency. Required. # TODO: verify source |
| ejector_model | count | 0 | [0, 1] | Selected ejector component index (0 = HEM 1D TESPy pression constante, 1 = Elbel 0D TESPy Elbel0DEjector). |
| eta_nozzle | dimensionless | requis | [0, 1] | Nozzle isentropic efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_mix | dimensionless | requis | [0, 1] | Mixing efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_diffuser | dimensionless | requis | [0, 1] | Diffuser efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_elbel | dimensionless | requis | [0, 1] | Elbel 0D ejector efficiency in [0, 1] (active for ejector_model = 1). Required. # TODO: verify source |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_is | 0.7 |
| eta_nozzle | 0.9 |
| eta_mix | 0.95 |
| eta_diffuser | 0.9 |
| eta_elbel | 0.65 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API.

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / ejector suction |
| 2 | comp_discharge | compressor discharge / condenser inlet |
| 3 | cond_outlet | condenser outlet / ejector motive inlet |
| 4 | nozzle_exit | motive nozzle exit |
| 5 | mixing_section | mixing section (constant-pressure mixing) |
| 6 | ejector_outlet | ejector outlet (separator inlet) |
| 7 | sep_vapor_out | separator vapor outlet / compressor suction |
| 8 | sep_liquid_out | separator liquid outlet |
| 9 | evap_inlet | expansion outlet / evaporator inlet |

## Schéma du circuit

```mermaid
flowchart LR
    load(("Cooling load"))
    evaporator["Evaporator"]
    ejector["Ejector (expansion device)"]
    separator[["Separator"]]
    compressor_1["Compressor"]
    condenser["Condenser"]
    expansion_valve["Expansion valve"]
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    evaporator -->|evap_outlet| ejector
    condenser -->|cond_outlet| ejector
    ejector -->|ejector_outlet| separator
    separator -->|sep_vapor_out| compressor_1
    separator -->|sep_liquid_out| expansion_valve
    expansion_valve -->|evap_inlet| evaporator
    compressor_1 -->|comp_discharge| condenser
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    power_source -.->|W_comp_1_W| compressor_1
```
<!-- GENERATED:end -->
