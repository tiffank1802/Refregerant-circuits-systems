# JSON contract, version 1.1

Single source of truth for the data exchanged between the physics backend
and any client (the React Flow canvas, scripts, a future in-browser port).
The pydantic models in `backend/api/schemas.py` implement it; tests check
that every schema field is documented here with the same unit string as in
the schema metadata.

## Résumé (français)

Le contrat v1.0 décrit toutes les données échangées entre le backend de
physique et ses clients (interface web, scripts, futur port navigateur).
Il est en unités SI partout (températures en K, pressions en Pa,
puissances en W, enthalpies massiques en J/kg, débits massiques en kg/s,
débits volumiques en m3/s, aires en m2) ; la conversion pour l'affichage (par exemple °C, kPa, kW)
est du ressort du client. Un nombre indisponible vaut `null`, jamais
`NaN` : un calcul qui échoue se signale par `status` (`ok`,
`not_converged`, `infeasible`, `out_of_domain`) et une `reason`, sans
aucun chiffre de substitution.

Chaque topologie est décrite par une `TopologySpec` (paramètres, défauts
et bornes, groupes, drapeau « illustrative » quand la valeur n'est pas
issue de la littérature). Une simulation renvoie un `Result` : COP avec sa
base (`cop_basis` : `electric`, `thermal` ou `hybrid` — les COPs de bases
différentes ne se classent jamais entre eux), puissances, débits nommés,
points d'état numérotés avec rôles stables et débit massique par état
(null aux points de branchement connus), diagnostics propres au cycle et
flux énergétiques (`flows`, totaux et par étage). Les critères communs
(exergie, énergie primaire) sont dans `CriteriaResult`, chaque valeur
`null` accompagnée de sa raison.

Le `Graph` décrit le circuit sans qu'aucun dessin ne soit codé en dur côté
client : nœuds typés par composant (évaporateur, compresseur, éjecteur,
ballon flash, séparateur, pompe, générateur, charge, source/sink de
chaleur, alimentation électrique) et arêtes réfrigérantes, de chaleur ou
de travail. La masse est conservée à chaque nœud réfrigérant, y compris
les nœuds de mélange et de séparation.

Côté HTTP, l'API v1 sert ces objets sous `/api/v1` : un statut physique
non-ok reste une réponse 200, tandis que les problèmes de requête sont
des 4xx avec l'enveloppe `{error: {code, message, field}}`. Les cartes de
sélection sont précalculées hors ligne et servies avec leur provenance ;
aucune ne porte de valeur de littérature sans source vérifiée. Les cartes
de sélection sont calculées avec des paramètres illustratifs (rendements,
T0, facteurs d'énergie primaire, vitesse en périphérie, coefficient de
travail) indiqués dans leur provenance ; elles ne sont pas validées contre
des données publiées.

## General rules

- SI units everywhere: K, Pa, J/kg, J/(kg K), kg/m3, W, kg/s, m3/s, m2, m/s.
  Conversion for display is the client's job.
- `NaN` and `Infinity` are never emitted. A value that is not available is `null`.
- Every top-level object carries `contract_version` (`"1.1"`).
- A failed computation is never hidden behind a number: `status` is one of
  `ok`, `not_converged`, `infeasible`, `out_of_domain`, with a `reason`.
- The client must not assume that the computation runs on a server.
- Unit strings are `1` for dimensionless numbers and `-` for fields that are not
  physical quantities. Every schema field carries its unit in the JSON schema
  (`unit` key); the keys of `flows`, `diagnostics` and criteria `values` have
  their units in `backend/api/units.py` and in the tables below.

## Versioning policy

- Additive changes (new fields, new node types, new keys in `flows`,
  `diagnostics` or criteria `values`) keep the major version: 1.x.
- Removing or renaming a field, or changing a unit or a meaning, bumps the
  major version.
- Clients ignore unknown fields.

## Conditions

| Field | Unit | Meaning |
|---|---|---|
| `T_evap_K` | K | number. Evaporating (suction saturation) temperature. |
| `T_cond_K` | K | number. Condensing temperature. |
| `Q_evap_W` | W | number. Required cooling duty. |
| `T_source_K` | K | number or null. Optional driving-source temperature (echoed only in v1.0). |

## TopologySpec

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | - | string. `"1.1"`. |
| `id` | - | string. Topology id (registry key). |
| `label` | - | string. Human-readable name. |
| `description` | - | string. Short description. |
| `family` | - | string. `electric`, `thermal` or `hybrid`; equals `cop_basis` of the results of this topology. |
| `parameters` | - | list of ParameterSpec. Static parameters. |
| `dynamic_parameters` | - | list of DynamicParameterSpec. Indexed parameters whose count depends on another parameter. |
| `conditions_used` | - | list of string. Condition fields that affect the physics. |

### ParameterSpec

| Field | Unit | Meaning |
|---|---|---|
| `name` | - | string. Parameter key in the request. |
| `label` | - | string. Display label. |
| `unit` | - | string. SI unit (`dimensionless`, `count`, `K`, `Pa`). |
| `kind` | - | string. `float` or `int` (`int` parameters are sent as numbers with an integer value). |
| `required` | - | boolean. The cycle returns `infeasible` when a required parameter is missing. |
| `default` | - | number or null. Only definitional constants have a default (for example `motive_superheat_K` = 0.0). |
| `min` | - | number or null. Lower bound when one exists. |
| `max` | - | number or null. Upper bound when one exists. |
| `description` | - | string. Meaning, including the `TODO: verify source` note for fixtures. |
| `illustrative` | - | boolean. `true` for efficiencies, factors and limits that are not literature values. |
| `source` | - | string or null. Citation; `null` until a source is verified. |
| `group` | - | string. Side-panel grouping (`compressor`, `ejector`, `pump`, `heat_exchanger`, `cycle`, `generator`). |
| `depends_on` | - | string or null. Name of the integer selector parameter that activates this parameter (for example `compressor_model`, `ejector_model`), or `null` if always active. |
| `active_values` | - | list of numbers or null. Selector values for which this parameter is active; `null` when `depends_on` is `null`. |
| `choices` | - | list of strings or null. Display labels for integer selector parameters (`0..len(choices)-1`); `null` for non-selector parameters. |

Inactive parameter rule (v1.1): a known parameter whose selector is not in `active_values` is accepted, ignored by the physics computation, and reported in `Result.warnings` (never silently ignored).

### DynamicParameterSpec

| Field | Unit | Meaning |
|---|---|---|
| `pattern` | - | string. Key pattern, for example `P_int_{k}_Pa`. |
| `index_from` | - | integer. First index `k`. |
| `index_to_expr` | - | string. Last index as an expression of other parameters, for example `n_stages-1`. |
| `unit` | - | string. SI unit. |
| `description` | - | string. Meaning and validity rule. |
| `optional` | - | boolean. `true`: either none or all indexed keys are given. |

## Result

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | - | string. `"1.1"`. |
| `topology_id` | - | string. Topology id. |
| `status` | - | string. `ok`, `not_converged`, `infeasible`, `out_of_domain`. |
| `reason` | - | string or null. Explanation when `status` is not `ok`, else null. |
| `warnings` | - | list of string. Non-fatal advisories. |
| `cop_basis` | - | string. `electric`, `thermal` or `hybrid`. COPs of different bases are never ranked against each other. |
| `COP` | 1 | number or null. `Q_evap / electric power` (electric, hybrid) or `Q_evap / Q_gen` (thermal). |
| `electric_power_W` | W | number or null. Compressor plus pump electric power. |
| `thermal_input_W` | W | number or null. Generator heat input (0 for electric cycles). |
| `mass_flows_kg_per_s` | kg/s | object. Named stream flows (keys depend on the topology). |
| `state_points` | - | list of StatePoint. |
| `stage_pressure_ratios` | 1 | list of number. One value per compressor stage. |
| `stage_discharge_temperatures_K` | K | list of number. One value per compressor stage. |
| `stage_suction_volume_flows_m3_per_s` | m3/s | list of number. One value per compressor stage. |
| `stage_intercooler_duties_W` | W | list of number. One value per intercooler. |
| `intercooler_duty_W` | W | number or null. Total intercooler duty, null without intercooler. |
| `suction_volume_flow_m3_per_s` | m3/s | number or null. First compressor suction (evaporator vapor for the steam jet). |
| `pressure_ratio` | 1 | number or null. `P_cond / P_evap`. |
| `discharge_temperature_K` | K | number or null. Last compressor discharge (ejector outlet for the steam jet). |
| `diagnostics` | - | object. Topology-specific scalars (entrainment ratio, velocities, areas in m2, ...). |
| `parameters` | - | object. Conditions and parameters actually used. |
| `flows` | W | object. Energy flows, see below. |

When `status` is not `ok`, numeric fields are null, lists are empty and
`flows` contains only `Q_evap_W`.

### StatePoint

| Field | Unit | Meaning |
|---|---|---|
| `index` | - | integer. Contiguous from 1, loop order documented in each cycle module. |
| `role` | - | string. Stable machine-readable id (`evap_outlet`, `comp2_discharge`, `tank1_liquid_out`, ...). |
| `label` | - | string. Human-readable label. |
| `T_K` | K | number or null. Temperature. |
| `P_Pa` | Pa | number or null. Pressure. |
| `h_J_per_kg` | J/kg | number or null. Specific enthalpy. |
| `s_J_per_kgK` | J/(kg K) | number or null. Specific entropy. |
| `rho_kg_per_m3` | kg/m3 | number or null. Density. |
| `x` | 1 | number or null. Vapor quality, null for single-phase states. |
| `mass_flow_kg_per_s` | kg/s | number or null. Flow of the stream at this state, null at branch points. |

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

| Field | Unit | Meaning |
|---|---|---|
| `Q_evap_W` | W | number or null. Cooling duty, from the conditions. |
| `Q_cond_W` | W | number or null. Condenser duty (existing result field). |
| `Q_gen_W` | W | number or null. Generator heat input, null for electric cycles. |
| `W_comp_W` | W | number or null. Total compressor power: the electric power for compression cycles, the compressor share for `ejector_boost`, null for `steam_jet_single`. |
| `W_pump_W` | W | number or null. Pump power: the electric power for `steam_jet_single`, the pump share for `ejector_boost`, null otherwise. |
| `Q_int_W` | W | number or null. Total intercooler duty, null without intercooler. |
| `W_comp_k_W` | W | number. Per-stage compressor power, k = 1..N: stage mass flow times (discharge enthalpy minus inlet enthalpy) of the stage states. Their sum equals `W_comp_W`. |
| `Q_int_k_W` | W | number. Per-intercooler duty, k = 1..N-1. |

### Empty lists and nulls by design

- The stage lists are empty for `steam_jet_single`, which has no compressor.
- For `n_stage_intercooler` with one stage there is no intercooler, so `intercooler_duty_W` and `flows.Q_int_W` are null.

## CriteriaResult

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | - | string. `"1.1"`. |
| `values` | - | object. Criterion name to number or null. |
| `reasons` | - | object. Criterion name to reason, for every null value. |
| `warnings` | - | list of string. Advisories (for example a zero primary-energy factor for heat). |
| `cop_basis` | - | string. Basis of the evaluated result. |

### Criteria units

| Criterion | Unit | Meaning |
|---|---|---|
| `cold_exergy_W` | W | Exergy of the cooling duty: `Q_evap * (T0 / T_evap - 1)`. |
| `electric_exergy_W` | W | Electric exergy input (equal to electric power). |
| `heat_exergy_W` | W | Exergy of the heat input: `Q_gen * (1 - T0 / T_heat)`, heat assumed supplied at `T_heat`. |
| `exergy_efficiency` | 1 | Cold exergy delivered divided by exergy input. |
| `primary_energy_W` | W | Primary energy input (electric and heat weighted by factors). |
| `primary_cop` | 1 | Cooling duty divided by primary energy input. |
| `carnot_ratio` | 1 | COP divided by the Carnot COP at the same temperatures. |
| `evaporator_vapor_volume_flow_m3_per_s_per_kW` | m3/s/kW | Evaporator vapor volume flow per kW of cooling. |
| `compressor_suction_volume_flow_m3_per_s_per_kW` | m3/s/kW | Compressor suction volume flow per kW of cooling. |
| `compressor_specific_work_total_J_per_kg` | J/kg | Total compressor specific work. |
| `n_wheels` | 1 | Wheel count from the simple head model: sum over stages of ceil(w / (psi * u_tip^2)). |
| `n_wheels_continuous` | 1 | Same sum without rounding up. |
| `tip_mach_first_wheel` | 1 | Tip speed divided by the speed of sound at the first compressor inlet. |
| `ejector_throat_area_m2_per_kW` | m2/kW | Ejector throat area per kW of cooling. |
| `ejector_nozzle_exit_area_m2_per_kW` | m2/kW | Ejector nozzle exit area per kW of cooling. |
| `ejector_mixing_area_m2_per_kW` | m2/kW | Ejector mixing area per kW of cooling. |
| `ejector_nozzle_exit_to_throat_ratio` | 1 | Nozzle exit to throat area ratio. |
| `ejector_mixing_to_throat_ratio` | 1 | Mixing to throat area ratio. |
| `discharge_temperature_K` | K | Discharge temperature. |
| `pressure_ratio` | 1 | Overall pressure ratio. |

### Diagnostics units

| Key | Unit | Meaning |
|---|---|---|
| `w_entrainment_ratio` | 1 | Entrainment ratio m_s/m_m of the ejector. |
| `nozzle_exit_velocity_m_per_s` | m/s | Motive nozzle exit velocity. |
| `nozzle_exit_quality` | 1 | Vapor quality at the motive nozzle exit. |
| `mixing_velocity_m_per_s` | m/s | Velocity in the ejector mixing section. |
| `ejector_discharge_pressure_Pa` | Pa | Pressure at the ejector outlet (diffuser exit, zero velocity). |
| `throat_area_m2` | m2 | Ejector motive-nozzle throat area. |
| `nozzle_exit_area_m2` | m2 | Ejector motive-nozzle exit area. |
| `mixing_area_m2` | m2 | Ejector mixing-section area. |
| `nozzle_exit_to_throat_area_ratio` | 1 | Nozzle exit to throat area ratio. |
| `mixing_to_throat_area_ratio` | 1 | Mixing to throat area ratio. |
| `w_solver_iterations` | 1 | Number of iterations used by the entrainment-ratio solver. |
| `n_roots` | 1 | Number of roots found by the ejector solver. |
| `separator_quality` | 1 | Vapor quality in the separator. |
| `discharge_to_evap_pressure_ratio` | 1 | Ejector discharge pressure divided by evaporator pressure. |
| `pressure_lift_Pa` | Pa | Pressure lift provided by the ejector. |
| `ejector_suction_volume_flow_m3_per_s` | m3/s | Suction volume flow at the ejector inlet. |
| `cop_thermal` | 1 | Thermal COP (Q_evap / Q_gen). |
| `heat_per_kW_cold` | 1 | Heat input per kW of cooling (W/W). |
| `compressor_inlet_temperature_K` | K | Compressor inlet temperature. |
| `compressor_inlet_superheat_K` | K | Compressor inlet superheat above saturation. |
| `compressor_power_W` | W | Compressor electric power. |
| `pump_power_W` | W | Pump electric power. |
| `cold_pump_power_W` | W | Cold-loop pump electric power (`open_base`). |
| `hot_pump_power_W` | W | Hot-loop pump electric power (`open_base`). |
| `cop_cycle` | 1 | Compressor-only COP `Q_evap / W_comp` (`open_base`). |
| `cop_machine` | 1 | Machine COP `Q_evap / (W_comp + W_pump)` (`open_base`). |
| `compressor_specific_work_J_per_kg` | J/kg | Compressor specific work. |

## Graph

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | - | string. `"1.1"`. |
| `topology_id` | - | string. Topology id. |
| `params_echo` | - | object. Parameters the graph was built with (the cascades depend on `n_stages`). |
| `nodes` | - | list of Node. |
| `edges` | - | list of Edge. |

### Node

| Field | Unit | Meaning |
|---|---|---|
| `id` | - | string. Unique within the graph. |
| `type` | - | string. Node type (`evaporator`, `condenser`, `compressor`, `flash_tank`, `intercooler`, `expansion_valve`, `ejector`, `generator`, `pump`, `separator`, `mixer`, `heat_sink`, `heat_source`, `power_source`, `load`). |
| `label` | - | string. Display label. |
| `stage` | - | integer or null. Stage index for compressors, tanks and intercoolers, else null. |
| `editable_params` | - | list of string. Parameter names shown in the node side panel. |
| `position` | - | object. Logical grid hint; the client may auto-layout. |

### Position

| Field | Unit | Meaning |
|---|---|---|
| `x` | - | integer. Logical grid x coordinate. |
| `y` | - | integer. Logical grid y coordinate. |

### Edge

| Field | Unit | Meaning |
|---|---|---|
| `id` | - | string. Unique within the graph. |
| `source` | - | string. Source node id. |
| `target` | - | string. Target node id. |
| `source_port` | - | string. Named port on the source node where the edge leaves (e.g. `motive`, `discharge`, `refrigerant_out`). |
| `target_port` | - | string. Named port on the target node where the edge lands (e.g. `suction`, `refrigerant_in`). |
| `kind` | - | string. `refrigerant`, `heat` or `work`. |
| `state_role` | - | string or null. Role of the state point on a refrigerant edge (the state leaving the source node), else null. |
| `flow_key` | - | string or null. Key into `flows` for heat and work edges, else null. |
| `mass_flow_kg_per_s` | kg/s | number or null. Refrigerant flow on the edge, null for heat and work edges. |
| `label` | - | string. Display label. |

Graph rules:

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

## Preset

Presets live in `backend/api/presets.py`; the physics core never reads them.

| Field | Unit | Meaning |
|---|---|---|
| `contract_version` | - | string. `"1.1"`. |
| `id` | - | string. Preset id, for example `illustrative_v1`. |
| `illustrative` | - | boolean. `true`: no value in the preset is a literature value. |
| `criteria_params` | - | object. Criteria parameters (see PresetCriteria). |
| `efficiencies` | - | object. Efficiency name to IllustrativeValue. |

### PresetCriteria

| Field | Unit | Meaning |
|---|---|---|
| `T0_rule` | - | string. Rule giving the reference temperature T0 for exergy, for example `T_cond - condenser_pinch`. |
| `condenser_pinch_K` | K | IllustrativeValue. Condenser pinch temperature difference. |
| `work_coefficient` | 1 | IllustrativeValue. Compressor work coefficient. |
| `tip_speed_m_per_s` | m/s | IllustrativeValue. Compressor tip speed. |
| `primary_energy_per_electric` | 1 | IllustrativeValue. Primary-energy factor per unit electric input. |
| `primary_energy_per_heat_scenarios` | 1 | object. Primary-energy factor per unit heat input, by scenario name. |

### IllustrativeValue

| Field | Unit | Meaning |
|---|---|---|
| `value` | - | number. The numeric value. |
| `illustrative` | - | boolean. `true` when the value is not a literature value. |
| `source` | - | string or null. Citation; `null` until a source is verified. |

## HTTP API (v1)

The data objects above are served unchanged through the REST layer
(`backend/api/app.py`, prefix `/api/v1`; interactive docs at
`/api/v1/docs`). The OpenAPI document (`/api/v1/openapi.json`) is the
authoritative reference for the request and response envelopes; the table
below lists the endpoints and the API-level rules.

| Method and path | Purpose |
|---|---|
| `GET /health` | liveness; contract, package, CoolProp and git versions |
| `GET /topologies`, `GET /topologies/{id}` | TopologySpec objects |
| `POST /graph` | circuit graph for a topology and parameters (no simulation; edge mass flows are null) |
| `POST /simulate` | `{topology_id, conditions, params, criteria_params | preset}` -> `{contract_version, result, criteria, graph, criteria_provenance}` |
| `POST /compare` | up to 8 topologies at shared conditions; items side by side, never ranked |
| `GET /presets` | named illustrative presets |
| `GET /water/saturation?T_min_K&T_max_K&n` | saturation curve (T, P, hf, hg, sf, sg, vf, vg) between the triple and critical points |
| `GET /maps`, `GET /maps/{name}` | precomputed selection maps (offline, `scripts/build_maps.py`) with their provenance |

Rules:

- A physics status other than `ok` (`infeasible`, `out_of_domain`,
  `not_converged`) is HTTP 200 with `result.status` and `result.reason`.
- Request problems are 4xx with the body
  `{"error": {"code", "message", "field"}}`; codes include
  `validation_error`, `missing_parameter`, `unknown_parameter`,
  `unknown_topology`, `unknown_preset`, `unknown_scenario`, `unknown_map`,
  `out_of_bounds`, `too_many_items`, `not_found`, `http_error`,
  `internal_error`. A computation exceeding the request timeout is 504 with
  code `timeout`.
- Identical `/simulate` requests are answered from a process-local cache
  with the response header `X-Cache: hit|miss`.
- CORS allows `localhost` and `127.0.0.1` origins only (any port) by default.
  The `*.e2b.app` origins are admitted only when the operator explicitly sets
  `R718_API_CORS_ALLOW_E2B_APP=1` (off by default).
- Request numbers must be JSON numbers: strings, booleans, `NaN` and
  `Infinity` are rejected.
- The server never runs a sweep; maps are precomputed offline and their
  JSON files carry the provenance block (see docs/maps_schema.md).
