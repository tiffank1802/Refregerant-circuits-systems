# JSON contract, version 1.0

Single source of truth for the data exchanged between the physics backend
and any client (the React Flow canvas, scripts, a future in-browser port).
The pydantic models in `backend/api/schemas.py` implement it; a test checks
that every schema field is documented here.

## General rules

- SI units everywhere: K, Pa, J/kg, J/(kg K), kg/m3, W, kg/s, m3/s, m2.
  Conversion for display is the client's job.
- `NaN` and `Infinity` are never emitted. A value that is not available is `null`.
- Every top-level object carries `contract_version` (`"1.0"`).
- A failed computation is never hidden behind a number: `status` is one of
  `ok`, `not_converged`, `infeasible`, `out_of_domain`, with a `reason`.
- The client must not assume that the computation runs on a server.

## Versioning policy

- Additive changes (new fields, new node types, new keys in `flows`,
  `diagnostics` or criteria `values`) keep the major version: 1.x.
- Removing or renaming a field, or changing a unit or a meaning, bumps the
  major version.
- Clients ignore unknown fields.

## Conditions

| Field | Unit | Meaning |
|---|---|---|
| `T_evap_K` | K | Evaporating (suction saturation) temperature |
| `T_cond_K` | K | Condensing temperature |
| `Q_evap_W` | W | Required cooling duty |
| `T_source_K` | K or null | Optional driving-source temperature (echoed only in v1.0) |

## TopologySpec

| Field | Type | Meaning |
|---|---|---|
| `contract_version` | string | `"1.0"` |
| `id` | string | Topology id (registry key) |
| `label` | string | Human-readable name |
| `description` | string | Short description |
| `family` | `electric` / `thermal` / `hybrid` | Equals `cop_basis` of the results of this topology |
| `parameters` | list of ParameterSpec | Static parameters |
| `dynamic_parameters` | list of DynamicParameterSpec | Indexed parameters whose count depends on another parameter |
| `conditions_used` | list of string | Condition fields that affect the physics |

ParameterSpec:

| Field | Type | Meaning |
|---|---|---|
| `name` | string | Parameter key in the request |
| `label` | string | Display label |
| `unit` | string | SI unit (`dimensionless`, `count`, `K`, `Pa`) |
| `kind` | `float` / `int` | `int` parameters are sent as numbers with an integer value |
| `required` | bool | The cycle returns `infeasible` when a required parameter is missing |
| `default` | number or null | Only definitional constants have a default (for example `motive_superheat_K` = 0.0) |
| `min` | number or null | Lower bound when one exists |
| `max` | number or null | Upper bound when one exists |
| `description` | string | Meaning, including the `TODO: verify source` note for fixtures |
| `illustrative` | bool | `true` for efficiencies, factors and limits that are not literature values |
| `source` | string or null | Citation; `null` until a source is verified |
| `group` | `compressor` / `ejector` / `pump` / `heat_exchanger` / `cycle` / `generator` | Side-panel grouping |

DynamicParameterSpec:

| Field | Type | Meaning |
|---|---|---|
| `pattern` | string | Key pattern, for example `P_int_{k}_Pa` |
| `index_from` | int | First index `k` |
| `index_to_expr` | string | Last index as an expression of other parameters, for example `n_stages-1` |
| `unit` | string | SI unit |
| `description` | string | Meaning and validity rule |
| `optional` | bool | `true`: either none or all indexed keys are given |

## Result

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | | `"1.0"` |
| `topology_id` | | Topology id |
| `status` | | `ok`, `not_converged`, `infeasible`, `out_of_domain` |
| `reason` | | Explanation when `status` is not `ok`, else null |
| `warnings` | | Non-fatal advisories |
| `cop_basis` | | `electric`, `thermal` or `hybrid`. COPs of different bases are never ranked against each other |
| `COP` | 1 | `Q_evap / electric power` (electric, hybrid) or `Q_evap / Q_gen` (thermal) |
| `electric_power_W` | W | Compressor plus pump electric power |
| `thermal_input_W` | W | Generator heat input (0 for electric cycles) |
| `mass_flows_kg_per_s` | kg/s | Named stream flows (keys depend on the topology) |
| `state_points` | | List of StatePoint |
| `stage_pressure_ratios` | 1 | One value per compressor stage |
| `stage_discharge_temperatures_K` | K | One value per compressor stage |
| `stage_suction_volume_flows_m3_per_s` | m3/s | One value per compressor stage |
| `stage_intercooler_duties_W` | W | One value per intercooler |
| `intercooler_duty_W` | W | Total intercooler duty, null without intercooler |
| `suction_volume_flow_m3_per_s` | m3/s | First compressor suction (evaporator vapor for the steam jet) |
| `pressure_ratio` | 1 | `P_cond / P_evap` |
| `discharge_temperature_K` | K | Last compressor discharge (ejector outlet for the steam jet) |
| `diagnostics` | SI | Topology-specific scalars (entrainment ratio, velocities, areas in m2, ...) |
| `parameters` | SI | Conditions and parameters actually used |
| `flows` | W | Energy flows, see below |

When `status` is not `ok`, numeric fields are null, lists are empty and
`flows` contains only `Q_evap_W`.

### StatePoint

| Field | Unit | Meaning |
|---|---|---|
| `index` | | Contiguous from 1, loop order documented in each cycle module |
| `role` | | Stable machine-readable id (`evap_outlet`, `comp2_discharge`, `tank1_liquid_out`, ...) |
| `label` | | Human-readable label |
| `T_K` | K | Temperature |
| `P_Pa` | Pa | Pressure |
| `h_J_per_kg` | J/kg | Specific enthalpy |
| `s_J_per_kgK` | J/(kg K) | Specific entropy |
| `rho_kg_per_m3` | kg/m3 | Density |
| `x` | 1 or null | Vapor quality, null for single-phase states |
| `mass_flow_kg_per_s` | kg/s or null | Flow of the stream at this state, null at branch points |

`mass_flow_kg_per_s` is derived from `mass_flows_kg_per_s` and the role, never
recomputed:

- `simple_stage`, `two_stage_intercooler`, `n_stage_intercooler`: every state carries the single loop flow.
- `two_stage_flash_tank`: `evap_outlet`, `comp1_discharge`, `tank1_liquid_out`, `evap_inlet` carry the evaporator flow; `cond_outlet`, `tank1_inlet`, `tank1_vapor_out`, `comp2_discharge` carry the condenser flow.
- `n_stage_flash_cascade`: `evap_outlet`, `evap_inlet`, `comp1_discharge` carry `m1`; `cond_outlet` carries the condenser flow `mN`; `tank{k}_inlet` carries `m{k+1}`; `tank{k}_liquid_out` carries `m{k}`; `tank{k}_vapor_out` and `comp{k+1}_discharge` carry `m{k+1}`.
- `steam_jet_single`: `generator_outlet`, `nozzle_exit`, `pump_outlet` carry the motive flow; `evap_outlet`, `evap_inlet` the suction flow; `mixing_section`, `ejector_outlet` the condenser flow.
- `ejector_expansion`: `cond_outlet`, `nozzle_exit`, `sep_vapor_out`, `comp_discharge` carry the motive flow; `evap_outlet`, `sep_liquid_out`, `evap_inlet` the suction flow; `mixing_section`, `ejector_outlet` their sum.
- `ejector_boost`: `gen_outlet`, `nozzle_exit`, `pump_outlet` carry the motive flow; `evap_outlet`, `evap_inlet` the suction flow; `mixing_section`, `ejector_outlet`, `comp_discharge` the compressor flow.

Branch points (null): `cond_outlet` in `steam_jet_single` and `ejector_boost`,
where the condensate splits between the pump and the expansion valve. The two
outgoing graph edges carry the two flows.

### flows

| Key | Meaning and derivation |
|---|---|
| `Q_evap_W` | Cooling duty, from the conditions |
| `Q_cond_W` | Condenser duty (existing result field) |
| `Q_gen_W` | Generator heat input, null for electric cycles |
| `W_comp_W` | Total compressor power: the electric power for compression cycles, the compressor share for `ejector_boost`, null for `steam_jet_single` |
| `W_pump_W` | Pump power: the electric power for `steam_jet_single`, the pump share for `ejector_boost`, null otherwise |
| `Q_int_W` | Total intercooler duty, null without intercooler |
| `W_comp_k_W` | Per-stage compressor power, k = 1..N: stage mass flow times (discharge enthalpy minus inlet enthalpy) of the stage states. Their sum equals `W_comp_W` |
| `Q_int_k_W` | Per-intercooler duty, k = 1..N-1 |

### Known gaps in 1.0

- `stage_suction_volume_flows_m3_per_s` is an empty list for `simple_stage`,
  `two_stage_flash_tank` and `two_stage_intercooler` (these cycles predate the
  field). Use `suction_volume_flow_m3_per_s` for the first stage.
- `stage_intercooler_duties_W` is an empty list for `two_stage_intercooler`;
  `intercooler_duty_W` and `flows.Q_int_1_W` hold its single duty.
- The stage lists are empty for `steam_jet_single`, which has no compressor.

Filling these lists is an additive change (1.x).

## CriteriaResult

| Field | Meaning |
|---|---|
| `contract_version` | `"1.0"` |
| `values` | Criterion name to number or null |
| `reasons` | Criterion name to reason, for every null value |
| `warnings` | Advisories (for example a zero primary-energy factor for heat) |
| `cop_basis` | Basis of the evaluated result |

Criteria names and units: `cold_exergy_W`, `electric_exergy_W`, `heat_exergy_W`,
`primary_energy_W` (W); `exergy_efficiency`, `primary_cop`, `carnot_ratio`,
`n_wheels`, `n_wheels_continuous`, `tip_mach_first_wheel`, `pressure_ratio`,
`ejector_nozzle_exit_to_throat_ratio`, `ejector_mixing_to_throat_ratio` (1);
`evaporator_vapor_volume_flow_m3_per_s_per_kW`,
`compressor_suction_volume_flow_m3_per_s_per_kW` (m3/s per kW of cooling);
`compressor_specific_work_total_J_per_kg` (J/kg); `ejector_throat_area_m2_per_kW`,
`ejector_nozzle_exit_area_m2_per_kW`, `ejector_mixing_area_m2_per_kW` (m2 per kW);
`discharge_temperature_K` (K).

## Graph

| Field | Meaning |
|---|---|
| `contract_version` | `"1.0"` |
| `topology_id` | Topology id |
| `params_echo` | Parameters the graph was built with (the cascades depend on `n_stages`) |
| `nodes` | List of Node |
| `edges` | List of Edge |

Node:

| Field | Meaning |
|---|---|
| `id` | Unique within the graph |
| `type` | `evaporator`, `condenser`, `compressor`, `flash_tank`, `intercooler`, `expansion_valve`, `ejector`, `generator`, `pump`, `separator`, `mixer`, `heat_sink`, `heat_source`, `power_source`, `load` |
| `label` | Display label |
| `stage` | Stage index for compressors, tanks and intercoolers, else null |
| `editable_params` | Parameter names shown in the node side panel |
| `position` | Logical grid hint with integer `x` and `y`; the client may auto-layout |

Edge:

| Field | Meaning |
|---|---|
| `id` | Unique within the graph |
| `source` | Source node id |
| `target` | Target node id |
| `kind` | `refrigerant`, `heat` or `work` |
| `state_role` | Role of the state point on a refrigerant edge (the state leaving the source node), else null |
| `flow_key` | Key into `flows` for heat and work edges, else null |
| `mass_flow_kg_per_s` | Refrigerant flow on the edge, null for heat and work edges |
| `label` | Display label |

Rules:

- One `load` node per graph with a heat edge to the evaporator (`Q_evap_W`);
  one `power_source` node with a work edge to every compressor (`W_comp_k_W`)
  and pump (`W_pump_W`); `heat_source` to generator (`Q_gen_W`); condenser and
  intercoolers to `heat_sink` (`Q_cond_W`, `Q_int_k_W`).
- Edge mass flows: each core graph edge carries a reference key into
  `mass_flows_kg_per_s` (or `total` = motive + suction); the serialization
  layer resolves it against the result.
- Mass is conserved at every node that has refrigerant edges: the sum of
  incoming edge flows equals the sum of outgoing ones, including the mixing
  and splitting nodes (ejector, flash tank, separator, condenser outlet split).
  No node type has intentionally non-conserved refrigerant flows. `load`,
  `power_source`, `heat_source` and `heat_sink` have no refrigerant edge.
- Internal roles, present in `state_points` but on no edge because they are
  inside the ejector: `nozzle_exit` and `mixing_section`.

## Presets

Presets live in `backend/api/presets.py`; the physics core never reads them.

| Field | Meaning |
|---|---|
| `id` | Preset id, for example `illustrative_v1` |
| `illustrative` | `true`: no value in the preset is a literature value |
| `criteria_params` | `T0_rule`, `condenser_pinch_K`, `work_coefficient`, `tip_speed_m_per_s`, `primary_energy_per_electric`, `primary_energy_per_heat_scenarios` |
| `efficiencies` | Efficiency name to IllustrativeValue |

IllustrativeValue: `value` (number), `illustrative` (bool), `source` (string or null).
