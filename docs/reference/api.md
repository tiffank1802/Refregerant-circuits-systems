# Référence de l'API HTTP

API « R718 cycles API », version 1.1 (contrat v1.0). Page générée par `scripts/gen_api_reference.py` depuis le snapshot OpenAPI commité `backend/tests/golden_http/openapi.json`.

Les titres et descriptions de champs restent en anglais : c'est le texte OpenAPI servi par l'API, donc le contrat public. Les unités sont celles de la clé `unit` des schémas (SI, voir `contract.md`).

Water (R718) refrigeration cycles: simulation, comparison criteria, circuit graphs and precomputed selection maps. SI units everywhere; see docs/contract.md. Physics statuses other than 'ok' are HTTP 200.

<!-- GENERATED:begin -->
## Points d'entrée

| Méthode | Chemin | Résumé |
|---|---|---|
| POST | /api/v1/compare | Post Compare |
| POST | /api/v1/graph | Post Graph |
| GET | /api/v1/health | Get Health |
| GET | /api/v1/maps | Get Maps |
| GET | /api/v1/maps/{name} | Get Map |
| GET | /api/v1/presets | Get Presets |
| POST | /api/v1/simulate | Post Simulate |
| GET | /api/v1/topologies | Get Topologies |
| GET | /api/v1/topologies/{topology_id} | Get Topology |
| GET | /api/v1/water/saturation | Get Saturation |

### POST /api/v1/compare

Post Compare

Run several topologies at the same conditions (no ranking).

Corps de requête : [CompareRequest](#comparerequest) (requis)

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | CompareResponse |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### POST /api/v1/graph

Post Graph

Circuit graph of a topology for the given parameters (no simulation).

Corps de requête : [GraphRequest](#graphrequest) (requis)

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | GraphOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/health

Get Health

Liveness and the versions every result depends on.

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | HealthOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/maps

Get Maps

List the available precomputed selection maps.

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | MapIndexOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/maps/{name}

Get Map

Return one precomputed selection map by name.

- Paramètre `name` (path, requis) : string

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | object |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/presets

Get Presets

Named illustrative presets (none of their values is a literature value).

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | PresetListOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### POST /api/v1/simulate

Post Simulate

Run one cycle; optionally evaluate the comparison criteria.

Corps de requête : [SimulateRequest](#simulaterequest) (requis)

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | SimulateResponse |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/topologies

Get Topologies

Every registered topology with its parameters.

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | TopologyListOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/topologies/{topology_id}

Get Topology

One topology with its parameters.

- Paramètre `topology_id` (path, requis) : string

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | TopologySpecOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

### GET /api/v1/water/saturation

Get Saturation

Saturation curve of water between the triple and critical points.

- Paramètre `T_min_K` (query, requis) : number
- Paramètre `T_max_K` (query, requis) : number
- Paramètre `n` (query, optionnel) : integer

| Code | Description | Schéma de réponse |
|---|---|---|
| 200 | Successful Response | SaturationOut |
| 404 | Unknown topology, preset or map | ErrorResponse |
| 422 | Invalid request | ErrorResponse |
| 504 | Computation exceeded the request timeout | ErrorResponse |

## Schémas de données

| Schéma | Description |
|---|---|
| [CompareItemIn](#compareitemin) |  |
| [CompareItemOut](#compareitemout) |  |
| [CompareRequest](#comparerequest) |  |
| [CompareResponse](#compareresponse) |  |
| [ConditionsIn](#conditionsin) | SI operating conditions (contract v1.0). |
| [CriteriaParamsIn](#criteriaparamsin) | Explicit comparison inputs (all required; none has a default). |
| [CriteriaProvenanceOut](#criteriaprovenanceout) |  |
| [CriteriaResultOut](#criteriaresultout) |  |
| [DynamicParameterSpecOut](#dynamicparameterspecout) |  |
| [EdgeOut](#edgeout) |  |
| [ErrorDetail](#errordetail) |  |
| [ErrorResponse](#errorresponse) |  |
| [FlowsOut](#flowsout) | Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
Q_int_k_W) are additive extras allowed here. |
| [GraphOut](#graphout) |  |
| [GraphRequest](#graphrequest) |  |
| [HealthOut](#healthout) |  |
| [IllustrativeValue](#illustrativevalue) | A numeric input that is NOT a literature value (source stays null). |
| [MapEntryOut](#mapentryout) |  |
| [MapIndexOut](#mapindexout) |  |
| [NodeOut](#nodeout) |  |
| [ParameterSpecOut](#parameterspecout) | One topology parameter as described to the UI. |
| [PositionOut](#positionout) |  |
| [PresetCriteriaOut](#presetcriteriaout) |  |
| [PresetListOut](#presetlistout) |  |
| [PresetOut](#presetout) |  |
| [PresetRef](#presetref) |  |
| [ResultOut](#resultout) |  |
| [SaturationOut](#saturationout) | Saturation curve of water between the triple and the critical point. |
| [SimulateRequest](#simulaterequest) |  |
| [SimulateResponse](#simulateresponse) |  |
| [StatePointOut](#statepointout) |  |
| [TopologyListOut](#topologylistout) |  |
| [TopologySpecOut](#topologyspecout) |  |

### CompareItemIn

| Champ | Type | Unité | Requis |
|---|---|---|---|
| label | string | null | - | non |
| params | object | - | non |
| topology_id | string | - | oui |

### CompareItemOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| criteria | [CriteriaResultOut](#criteriaresultout) | null | - | non |
| label | string | - | oui |
| result | [ResultOut](#resultout) | - | oui |
| topology_id | string | - | oui |

### CompareRequest

| Champ | Type | Unité | Requis |
|---|---|---|---|
| conditions | [ConditionsIn](#conditionsin) | - | oui |
| criteria_params | [CriteriaParamsIn](#criteriaparamsin) | null | - | non |
| items | array[[CompareItemIn](#compareitemin)] | - | oui |
| preset | [PresetRef](#presetref) | null | - | non |

### CompareResponse

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| criteria_provenance | [CriteriaProvenanceOut](#criteriaprovenanceout) | null | - | non |
| items | array[[CompareItemOut](#compareitemout)] | - | oui |

### ConditionsIn

SI operating conditions (contract v1.0).

| Champ | Type | Unité | Requis |
|---|---|---|---|
| Q_evap_W | number | W | oui |
| T_cond_K | number | K | oui |
| T_evap_K | number | K | oui |
| T_source_K | number | null | K | non |

### CriteriaParamsIn

Explicit comparison inputs (all required; none has a default).

| Champ | Type | Unité | Requis |
|---|---|---|---|
| T0_K | number | K | oui |
| heat_source_temperature_K | number | null | K | non |
| primary_energy_per_electric | number | 1 | oui |
| primary_energy_per_heat | number | 1 | oui |
| tip_speed_m_per_s | number | m/s | oui |
| work_coefficient | number | 1 | oui |

### CriteriaProvenanceOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| T0_K | number | K | oui |
| illustrative | boolean | null | - | non |
| preset_id | string | null | - | non |
| scenario | string | null | - | non |

### CriteriaResultOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| cop_basis | string | - | oui |
| reasons | object | - | non |
| values | object | - | non |
| warnings | array[string] | - | non |

### DynamicParameterSpecOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| description | string | - | oui |
| index_from | integer | - | oui |
| index_to_expr | string | - | oui |
| optional | boolean | - | non |
| pattern | string | - | oui |
| unit | string | - | oui |

### EdgeOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| flow_key | string | null | - | non |
| id | string | - | oui |
| kind | string | - | oui |
| label | string | - | oui |
| mass_flow_kg_per_s | number | null | kg/s | non |
| source | string | - | oui |
| state_role | string | null | - | non |
| target | string | - | oui |

### ErrorDetail

| Champ | Type | Unité | Requis |
|---|---|---|---|
| code | string | - | oui |
| field | string | null | - | non |
| message | string | - | oui |

### ErrorResponse

| Champ | Type | Unité | Requis |
|---|---|---|---|
| error | [ErrorDetail](#errordetail) | - | oui |

### FlowsOut

Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
Q_int_k_W) are additive extras allowed here.

| Champ | Type | Unité | Requis |
|---|---|---|---|
| Q_cond_W | number | null | W | non |
| Q_evap_W | number | null | W | non |
| Q_gen_W | number | null | W | non |
| Q_int_W | number | null | W | non |
| W_comp_W | number | null | W | non |
| W_pump_W | number | null | W | non |

### GraphOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| edges | array[[EdgeOut](#edgeout)] | - | oui |
| nodes | array[[NodeOut](#nodeout)] | - | oui |
| params_echo | object | - | non |
| topology_id | string | - | oui |

### GraphRequest

| Champ | Type | Unité | Requis |
|---|---|---|---|
| params | object | - | non |
| topology_id | string | - | oui |

### HealthOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| api_version | string | - | oui |
| contract_version | string | - | non |
| coolprop_version | string | - | oui |
| git_commit | string | null | - | non |
| package_version | string | - | oui |
| status | string | - | non |

### IllustrativeValue

A numeric input that is NOT a literature value (source stays null).

| Champ | Type | Unité | Requis |
|---|---|---|---|
| illustrative | boolean | - | non |
| source | string | null | - | non |
| value | number | - | oui |

### MapEntryOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| constraint_set | string | null | - | non |
| criterion | string | null | - | non |
| illustrative | boolean | null | - | non |
| name | string | - | oui |
| parsimonious | boolean | - | non |
| scenario | string | null | - | non |

### MapIndexOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| maps | array[[MapEntryOut](#mapentryout)] | - | non |
| maps_dir_exists | boolean | - | oui |

### NodeOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| editable_params | array[string] | - | non |
| id | string | - | oui |
| label | string | - | oui |
| position | [PositionOut](#positionout) | - | oui |
| stage | integer | null | - | non |
| type | string | - | oui |

### ParameterSpecOut

One topology parameter as described to the UI.

| Champ | Type | Unité | Requis |
|---|---|---|---|
| active_values | array[integer | number] | null | - | non |
| choices | array[string] | null | - | non |
| default | number | null | - | non |
| depends_on | string | null | - | non |
| description | string | - | oui |
| group | string | - | oui |
| illustrative | boolean | - | oui |
| kind | string | - | oui |
| label | string | - | oui |
| max | number | null | - | non |
| min | number | null | - | non |
| name | string | - | oui |
| required | boolean | - | oui |
| source | string | null | - | non |
| unit | string | - | oui |

### PositionOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| x | integer | - | oui |
| y | integer | - | oui |

### PresetCriteriaOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| T0_rule | string | - | oui |
| condenser_pinch_K | [IllustrativeValue](#illustrativevalue) | K | oui |
| primary_energy_per_electric | [IllustrativeValue](#illustrativevalue) | 1 | oui |
| primary_energy_per_heat_scenarios | object | 1 | oui |
| tip_speed_m_per_s | [IllustrativeValue](#illustrativevalue) | m/s | oui |
| work_coefficient | [IllustrativeValue](#illustrativevalue) | 1 | oui |

### PresetListOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| presets | array[[PresetOut](#presetout)] | - | oui |

### PresetOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| criteria_params | [PresetCriteriaOut](#presetcriteriaout) | - | oui |
| efficiencies | object | - | oui |
| id | string | - | oui |
| illustrative | boolean | - | non |

### PresetRef

| Champ | Type | Unité | Requis |
|---|---|---|---|
| preset_id | string | - | oui |
| scenario | string | - | oui |

### ResultOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| COP | number | null | 1 | non |
| contract_version | string | - | non |
| cop_basis | string | - | oui |
| diagnostics | object | - | non |
| discharge_temperature_K | number | null | K | non |
| electric_power_W | number | null | W | non |
| flows | [FlowsOut](#flowsout) | W | non |
| intercooler_duty_W | number | null | W | non |
| mass_flows_kg_per_s | object | kg/s | non |
| parameters | object | - | non |
| pressure_ratio | number | null | 1 | non |
| reason | string | null | - | non |
| stage_discharge_temperatures_K | array[number] | K | non |
| stage_intercooler_duties_W | array[number] | W | non |
| stage_pressure_ratios | array[number] | 1 | non |
| stage_suction_volume_flows_m3_per_s | array[number] | m3/s | non |
| state_points | array[[StatePointOut](#statepointout)] | - | non |
| status | string | - | oui |
| suction_volume_flow_m3_per_s | number | null | m3/s | non |
| thermal_input_W | number | null | W | non |
| topology_id | string | - | oui |
| warnings | array[string] | - | non |

### SaturationOut

Saturation curve of water between the triple and the critical point.

| Champ | Type | Unité | Requis |
|---|---|---|---|
| P_Pa | array[number] | Pa | oui |
| T_K | array[number] | K | oui |
| T_critical_K | number | K | oui |
| T_triple_K | number | K | oui |
| contract_version | string | - | non |
| hf_J_per_kg | array[number] | J/kg | oui |
| hg_J_per_kg | array[number] | J/kg | oui |
| sf_J_per_kgK | array[number] | J/(kg K) | oui |
| sg_J_per_kgK | array[number] | J/(kg K) | oui |
| vf_m3_per_kg | array[number] | m3/kg | oui |
| vg_m3_per_kg | array[number] | m3/kg | oui |

### SimulateRequest

| Champ | Type | Unité | Requis |
|---|---|---|---|
| conditions | [ConditionsIn](#conditionsin) | - | oui |
| criteria_params | [CriteriaParamsIn](#criteriaparamsin) | null | - | non |
| params | object | - | non |
| preset | [PresetRef](#presetref) | null | - | non |
| topology_id | string | - | oui |

### SimulateResponse

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| criteria | [CriteriaResultOut](#criteriaresultout) | null | - | non |
| criteria_provenance | [CriteriaProvenanceOut](#criteriaprovenanceout) | null | - | non |
| graph | [GraphOut](#graphout) | - | oui |
| result | [ResultOut](#resultout) | - | oui |

### StatePointOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| P_Pa | number | null | Pa | non |
| T_K | number | null | K | non |
| h_J_per_kg | number | null | J/kg | non |
| index | integer | - | oui |
| label | string | - | oui |
| mass_flow_kg_per_s | number | null | kg/s | non |
| rho_kg_per_m3 | number | null | kg/m3 | non |
| role | string | - | oui |
| s_J_per_kgK | number | null | J/(kg K) | non |
| x | number | null | 1 | non |

### TopologyListOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| contract_version | string | - | non |
| topologies | array[[TopologySpecOut](#topologyspecout)] | - | oui |

### TopologySpecOut

| Champ | Type | Unité | Requis |
|---|---|---|---|
| conditions_used | array[string] | - | oui |
| contract_version | string | - | non |
| description | string | - | oui |
| dynamic_parameters | array[[DynamicParameterSpecOut](#dynamicparameterspecout)] | - | non |
| family | string | - | oui |
| id | string | - | oui |
| label | string | - | oui |
| parameters | array[[ParameterSpecOut](#parameterspecout)] | - | oui |
<!-- GENERATED:end -->
