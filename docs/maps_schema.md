# Selection map JSON schema (v1)

Exported by `examples/step4b_selection_map.py` into `output/maps/` — these
files are what the future API (Step 5) will serve. One file per
(criterion, scenario, constraint set) combination, plus a
`__parsimonious` variant per combination:

```
{criterion}__{scenario}__{constraint_set}.json
{criterion}__{scenario}__{constraint_set}__parsimonious.json
```

## Top-level keys

| Key | Type | Meaning |
|---|---|---|
| `T_evap_C` | list[float] | Row axis (evaporating temperature, °C), ascending |
| `T_cond_C` | list[float] | Column axis (condensing temperature, °C), ascending |
| `winner` | matrix | Winning variant name per grid point, or `null` |
| `winner_basis` | matrix | `cop_basis` of the winner (`electric`/`thermal`/`hybrid`) or `null` |
| `parsimonious_winner` | matrix | Winner under the parsimony tolerance (see provenance), or `null` |
| `value` | matrix | Criterion value of the (parsimonious) winner, or `null` |
| `margin` | matrix | Relative margin over the runner-up, or `null` |
| `n_compression_stages` | matrix | Compression stages of the (parsimonious) winner, or `null` |
| `free_cooling_possible` | matrix[bool] | `T0_K <= T_evap_K` at that point (optimistic bound) |
| `units` | object | Unit string per axis/matrix (see below) |
| `provenance` | object | All inputs the map was computed with (see below) |

Matrices are lists of rows (one per `T_evap_C`) of lists (one per
`T_cond_C`). Missing grid points and NaN values are encoded as `null`.

## Units

`units` maps every axis/matrix key to its unit string, e.g.
`T_evap_C: "degC"`, `value: "dimensionless"` for COP-like criteria,
`margin: "1 (relative)"`, `n_compression_stages: "count"`,
`free_cooling_possible: "bool"`.

## Provenance

Every exported map carries a `provenance` object with
`"illustrative": true` and all illustrative inputs used: cycle
efficiencies (`eta_is`, `eta_nozzle`, `eta_mix`, `eta_diffuser`,
`eta_pump`), primary-energy factors (`primary_energy_per_electric`,
`primary_energy_per_heat` by scenario), `condenser_pinch_K`,
`work_coefficient`, `tip_speed_m_per_s`, the `T0_rule`
(`T0_K = T_cond_K - condenser_pinch_K`), the `constraint_set` applied
(name + limits, `null` when unconstrained), `criterion`, `scenario`,
and — for parsimonious maps — `parsimony_tol` and `complexity_order`.
