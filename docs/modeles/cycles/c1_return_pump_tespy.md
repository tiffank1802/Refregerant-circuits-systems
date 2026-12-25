# Cycle C1 en précompression TESPy V2 (repompage vers le condenseur)

> TESPy V2 R718 pre-compression cycle with separator, vapour compressor, return liquid pump to condenser and motive pump on condensed liquid. Selectable TESPy ejector: Elbel 0D (Elbel0DEjector) or HEM 1D constant-pressure. State points 1..12 contiguous.

Principe : le liquide condensé sortant du condenseur est divisé en deux branches. La première traverse la pompe motrice (`pump_pr`, `pump_eta_s`) et détend son énergie dans l'éjecteur TESPy (`Elbel0DEjector` ou `hem_constant_pressure`) pour pré-comprimer la vapeur sortant de l'évaporateur jusqu'à la pression de décharge `p_d` imposée (`p_d = ratio × p_evap`, strictement entre `p_evap` et `p_cond`). Le mélange diphasique entre dans le séparateur : la vapeur saturée est comprimée vers le condenseur par le compresseur (`eta_is`), tandis que le liquide saturé est repompé vers le condenseur par la pompe de retour (`return_pump_eta_s`). La seconde branche du condensat se détend par le détendeur d'alimentation vers l'évaporateur.

Le cycle complet est résolu en TESPy (`cycles_tespy/c1_return_pump.py`) puis mis à l'échelle linéairement vers `Q_evap_W`. Le COP électrique comptabilise le compresseur, la pompe motrice et la pompe de retour. Aucune valeur de seuil C1 n'est utilisée comme critère d'acceptation (voir [c1_precompression_tespy.md](c1_precompression_tespy.md)). Tous les rendements et ratios de pompe sont des valeurs d'exemple illustratives (`# TODO: verify source`).

<!-- GENERATED:begin -->
## Paramètres

| Nom | Unité | Défaut | Bornes | Description |
|---|---|---|---|---|
| ejector_model | count | 0 | [0, 1] | Selected TESPy ejector component index (0 = HEM 1D constant-pressure TESPy, 1 = Elbel 0D TESPy Elbel0DEjector). |
| eta_elbel | dimensionless | requis | [0, 1] | Elbel 0D ejector efficiency in [0, 1] (active for ejector_model = 1). Required. # TODO: verify source |
| eta_nozzle | dimensionless | requis | [0, 1] | HEM TESPy motive nozzle efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_mix | dimensionless | requis | [0, 1] | HEM TESPy mixing efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_diffuser | dimensionless | requis | [0, 1] | HEM TESPy diffuser efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source |
| eta_is | dimensionless | requis | [0, 1] | Compressor isentropic efficiency in (0, 1]. Required. # TODO: verify source |
| pump_pr | dimensionless | requis | [1, 10] | Motive pump pressure ratio (> 1.0). Required. # TODO: verify source |
| pump_eta_s | dimensionless | requis | [0, 1] | Motive pump isentropic efficiency in (0, 1]. Required. # TODO: verify source |
| return_pump_eta_s | dimensionless | requis | [0, 1] | Return liquid pump isentropic efficiency in (0, 1]. Required. # TODO: verify source |
| discharge_to_evap_pressure_ratio | dimensionless | requis | [1, 5] | Imposed ejector discharge-to-evaporator pressure ratio p_d / p_evap (> 1, p_d < p_cond). Required. |

## Exemple documenté

Conditions : T_evap_K = 278.15 K, T_cond_K = 318.15 K, Q_evap_W = 1000 W.

| Paramètre | Valeur d'exemple |
|---|---|
| eta_elbel | 0.65 |
| eta_nozzle | 0.9 |
| eta_mix | 0.95 |
| eta_diffuser | 0.9 |
| eta_is | 0.7 |
| pump_pr | 1.05 |
| pump_eta_s | 0.7 |
| return_pump_eta_s | 0.7 |
| discharge_to_evap_pressure_ratio | 1.3 |

Point de conception d'exemple, aucune valeur de littérature : rendements du preset illustratif de l'API, paramètres illustratifs C1 TESPy (# TODO: verify source).

## Points d'état de l'exemple

Index, rôle et définition seulement : aucune valeur calculée (elles dépendent des conditions et sont produites par l'API).

| Index | Rôle | Définition |
|---|---|---|
| 1 | evap_outlet | evaporator outlet / ejector suction |
| 2 | ejector_motive_in | motive pump outlet / ejector primary inlet |
| 3 | ejector_outlet | ejector discharge / separator inlet |
| 4 | sep_vapor_out | separator vapour outlet / compressor suction |
| 5 | sep_liquid_out | separator liquid outlet / return pump suction |
| 6 | comp_discharge | compressor discharge / condenser vapour inlet |
| 7 | return_pump_out | return pump discharge / condenser liquid inlet |
| 8 | cond_inlet | condenser inlet (merged streams) |
| 9 | cond_outlet | condenser outlet / flow splitter inlet |
| 10 | motive_pump_in | motive pump suction |
| 11 | evap_feed | evaporator feed valve inlet |
| 12 | evap_inlet | evaporator inlet (after expansion valve) |

## Schéma du circuit

```mermaid
flowchart LR
    load(("Cooling load"))
    evaporator["Evaporator"]
    evap_valve["Evaporator expansion valve"]
    ejector["Ejector (TESPy)"]
    motive_pump["Motive pump"]
    separator[["Separator"]]
    compressor_1["Compressor"]
    return_pump["Return pump"]
    condenser_merge["Condenser inlet merge"]
    condenser["Condenser"]
    condenser_splitter["Condensate splitter"]
    heat_sink(("Heat sink"))
    power_source(("Electric supply"))
    evap_valve -->|evap_inlet| evaporator
    evaporator -->|evap_outlet| ejector
    motive_pump -->|ejector_motive_in| ejector
    ejector -->|ejector_outlet| separator
    separator -->|sep_vapor_out| compressor_1
    separator -->|sep_liquid_out| return_pump
    compressor_1 -->|comp_discharge| condenser_merge
    return_pump -->|return_pump_out| condenser_merge
    condenser_merge -->|cond_inlet| condenser
    condenser -->|cond_outlet| condenser_splitter
    condenser_splitter -->|motive_pump_in| motive_pump
    condenser_splitter -->|evap_feed| evap_valve
    load -.->|Q_evap_W| evaporator
    condenser -.->|Q_cond_W| heat_sink
    power_source -.->|W_comp_1_W| compressor_1
    power_source -.->|W_pump_1_W| motive_pump
    power_source -.->|W_pump_2_W| return_pump
```
<!-- GENERATED:end -->
