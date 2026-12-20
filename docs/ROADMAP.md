# Roadmap

## How to use this file
- Work on ONE step at a time, only when I tell you which one. Each step starts in plan mode
  (no code), you wait for my approval, then you implement, run tests, report, and stop.
- All AGENTS.md rules stay in force: no invented literature values (required inputs,
  fixtures marked TODO), status/reason instead of fake numbers, contiguous state points with
  role ids, pure physics core (no pydantic/FastAPI/pandas in components, cycles, criteria),
  separate commits for refactors, golden diffs additive only, tests for every invariant.
- The contract is versioned (docs/contract.md). Additive changes keep 1.x.
- Anything that needs a literature value, a choice between modelling options, or a trade-off
  that changes results: ask me in the plan instead of choosing.

## DONE
1 physics core · 2a-2d compression cycles (flash/intercooler, N stages) · 2c P_int optimum ·
3a steam jet · 3b ejector expansion · 3c ejector boost · 4a criteria · 4b sweeps/maps ·
4c speed/parsimony/sensitivity/JSON maps · 5a contract v1.0, schemas, graphs.

## PHASE A: finish the backend platform
A0 (small, now) Fill the known gaps of contract 1.0: stage_suction_volume_flows_m3_per_s for
   simple_stage and the two-stage cycles; stage_intercooler_duties_W for two_stage_intercooler.
   Additive cycle change, golden diff shows only new/filled keys, separate commit, update contract.
   Also: fix doc-unit verification (test that the unit strings in docs/contract.md match the
   schema field metadata, not only the names).
A1 (5b) FastAPI backend, versioned under /api/v1:
   GET /health; GET /topologies; GET /topologies/{id}; POST /graph (topology + params -> Graph);
   POST /simulate (topology, conditions, params, optional criteria params or preset id ->
   {contract_version, result, criteria, graph}); POST /compare (<= 8 items, same conditions);
   GET /presets; GET /water/saturation (T range -> P, hf, hg, sf, sg, vf, vg for the p-h, T-s
   and p-v diagrams); GET /maps and GET /maps/{name} (serve the precomputed JSON, with provenance).
   Physics non-ok statuses are HTTP 200 with result.status != ok; programmer or validation errors
   are 4xx with {error: {code, message, field}}. Request timeout, input bounds from ParameterSpec,
   CORS for localhost, OpenAPI docs, process-local caching of identical simulate requests,
   structured logging. No live sweeps (too slow): maps come from scripts/build_maps.py (offline).
   Tests with the FastAPI TestClient, golden API responses, an OpenAPI snapshot test.

## PHASE B: interactive platform (frontend)
B1 (6a) Vite + React + TypeScript (strict), React Flow, Zustand, Plotly or ECharts. Skeleton:
   fetch /topologies, topology selector, global conditions as sliders + numeric inputs
   (display in C, send K), call /simulate with debounce, render the graph from the API (nodes,
   edges colored by kind, state points labels). No hard-coded circuit drawings.
B2 (6b) Node panels: click a component -> side panel with its editable_params (from the
   contract), re-simulate, reset to defaults, save/load configuration JSON, "illustrative"
   badge on every parameter whose spec says illustrative. Dynamic parameters (P_int_k_Pa, n_stages)
   rebuild the graph.
B3 (6c) Results panel: COP with its basis, powers, flows, discharge temperatures, per-stage table,
   warnings, status/reason display (never show numbers when status != ok); p-h diagram of the
   cycle over the saturation dome (state points from the result), T-s diagram.
B4 (6d) Comparison page: pick several topologies with shared conditions, table + bar charts +
   overlaid p-h diagrams, criteria scenarios (waste heat / boiler) with presets.
B5 (6e) Selection maps page: heatmaps from /maps (winner, parsimonious winner, margin, stage
   count, free-cooling mask, break-even), constraint sets, a permanent banner when
   provenance.illustrative is true.
B6 (6f) Quality: error and loading states, keyboard accessibility, FR/EN texts in resource files,
   Vitest unit tests, one Playwright smoke test (select topology, move a slider, see results),
   type-check and build in CI.

## PHASE C: missing physics that changes the results (do before trusting the maps)
C1 Vapor-line pressure drops and ducts. At about 0.87 kPa a loss of 100 Pa is about 11 % of the
   suction pressure. New component: line pressure drop (Darcy-Weisbach with compressible
   vapor, friction factor correlation and fittings K values as REQUIRED inputs with sources or
   TODO), applied on the evaporator-compressor suction line, interstage lines and the
   compressor-condenser line, per cycle optional parameters (zero loss by default = current
   behavior). Report the COP penalty vs duct diameter, and the minimal duct diameter per kW.
C2 Heat exchangers with pinch and area: evaporator, condenser, intercooler (LMTD / epsilon-NTU,
   required pinch and U values as inputs), and a direct-contact condenser option (spray/
   barometric, common with water). Outputs: UA, area, approach temperatures, cooling-water
   flow. Add as optional parameters; saturated-outlet abstractions remain the default.
C3 Exergy destruction by component for every cycle (compressor, ejector sections, valves,
   heat exchangers, tank, pump, condenser): criteria module, test that the sum of destructions
   plus exergy out equals exergy in (1e-6). Expose in the contract and the UI as a waterfall
   or bar chart: this answers "why" a circuit wins.
C4 Non-condensable gases and purge penalty (simple parametric model, required inputs, clearly
   flagged as a model with a TODO source): effect on condenser pressure and purge power.
C5 Properties backend: IF97 (and optionally tabulated) behind PropertyBackend, with a test
   comparing to CoolProp over the project range (report the max deviation), selectable per
   request; document the speed gain. Prerequisite for any in-browser (Pyodide/WASM) future.
   split props.py: protocol + errors vs CoolProp backend; update the source-scan rule accordingly

## PHASE D: the two sizing objectives of the project
D1 Centrifugal compressor, level 2 (turbomachine 1D): specific speed and diameter (Cordier-type
   diagram data as a sourced table or TODO), Euler work, velocity triangles at design, tip speed
   and tip Mach limits, impeller sizes (inlet eye, outlet diameter, width), rotational speed,
   number of impellers per thermodynamic stage, efficiency estimate by a sourced correlation
   (required model choice: ask me), choke and surge margins (simple). Coupling: eta_is
   becomes an output of the design inside a fixed-point iteration with the cycle, with a
   convergence status. Compare with the constant-eta results; replace the crude wheel count
   (psi, u_tip) in criteria with the designed count. Optional afterwards: axial stages.
D2 Ejector, level 2: (a) non-zero suction velocity and a suction nozzle; (b) constant-area
   mixing with possible shock vs constant-pressure mixing, as selectable models; (c) choking
   criterion of the secondary stream (critical mode): reject or flag w values the mixing
   section cannot pass; (d) off-design curve w vs P_cond at fixed geometry (critical and
   subcritical modes); (e) geometry optimization (area ratios, diffuser angle, nozzle
   position) with scipy, objective = entrainment ratio or system COP, constraints from (c);
   (f) optional non-equilibrium nozzle model (metastable expansion / Wilson line) ONLY with a
   sourced model, otherwise keep HEM and the warning. (g) validation case(s) from published
   water-vapor ejector data supplied by me.
D3 More topologies (each with graph(), tests, goldens, contract entries): multi-stage steam jet
   (series ejectors with intermediate condensers, and without), parallel ejectors, ejector at an
   intermediate pressure between two compressors, double evaporator with ejector, ejector
   expansion with two-stage compression, compressor with economizer injection. Use the same
   registry, roles and mass-conservation invariants.
D4 Unequal pressure splits for N stages (SLSQP on log-pressure fractions), parsimony reporting,
   and joint optimization of (N, split) per grid point.
D5 Multi-objective optimization (pymoo or Optuna, OUTSIDE the physics core): COP or exergy
   efficiency, designed wheel count, compressor swept volume or impeller diameter, ejector
   size, water use. Pareto fronts per condition, exported as JSON for the UI. Fixed seeds.

## PHASE E: datacenter and industrial water-cooling set (reduced models, clearly labeled)
E1 Common context: Conditions extension with ambient dry/wet bulb temperatures and a heat sink
   model (cooling tower or dry cooler: Merkel or NTU model, approach, water consumption),
   chilled water temperature levels typical of datacenters and warm-water liquid cooling loops.
E2 Cycles and systems: free cooling (air/water-side economizer) as a function of outdoor
   temperature, hybrid free cooling + compression with switching, direct and indirect evaporative
   cooling, thermal storage tank (lumped), conventional HFO/HFC centrifugal chiller reference
   (Carnot fraction as REQUIRED input), LiBr-water absorption (single and double effect, property
   correlations with sources or TODO, ask me before choosing), silica-gel/water adsorption
   (reduced cycle model), liquid cooling loop with heat reuse.
E3 Indicators: partial PUE, WUE, ERE, CLF, annual energy and water from an hourly weather CSV
   and a load profile (inputs supplied by me), part-load curves for each system (documented
   assumptions, no invented curves). Add to criteria, contract, and UI.
E4 Dynamic behavior is OUT OF SCOPE unless I ask (Modelica/FMU export would be a separate project).

## PHASE F: credibility (runs in parallel; blocks any claim in a report)
F1 Replace every illustrative fixture by a sourced value. I will provide the references and
   numbers. You add them as named parameter sets with a source field; the illustrative flag
   turns false only for sourced values.
F2 Validation suite: for each cycle family, reproduce at least one published result
   (COP, entrainment ratio, discharge temperature) within a stated tolerance, stored as test
   data with the citation I provide. If no reference is available the step stays open: do not
   fabricate one.
F3 Uncertainty and robustness: Monte Carlo (fixed seed) or Latin hypercube over the uncertain
   parameters (efficiencies, ejector coefficients, pinch, psi, tip speed, primary-energy factors,
   ranges as inputs from me); output per grid point the probability that each topology wins,
   the median and spread of the criterion, and a "robust winner" map. First-order sensitivity
   indices (Sobol or Morris) on the main criteria. This is what turns the maps into
   defensible conclusions.
F4 Optional CFD bridge: export the 1D ejector geometry and boundary conditions as an OpenFOAM
   (or generic) case template, and an importer that recalibrates eta_nozzle/eta_mix/eta_diffuser
   from CFD results I provide. Only after D2.

## PHASE G: delivery
G1 Report generator: Markdown (and PDF if feasible) with conditions, assumptions, provenance,
   selection maps, Pareto fronts, exergy destruction breakdown, validation status, limitations.
   Every number traceable to a run (config JSON + git commit + library versions).
G2 Engineering quality: ruff, mypy (strict for r718_cycles), CI (pytest, type-check, front-end
   build and tests), pinned dependency versions (CoolProp version recorded in every output),
   Dockerfile or compose for backend + frontend, README with run instructions, a generated
   assumptions/limitations page from the docstrings, CHANGELOG, tagged releases.
G3 Deployment options (report, do not decide): fully static site (precomputed maps + frontend)
   plus a small Python backend for /simulate; or in-browser with Pyodide if C5 shows it is
   feasible. Measure and report; I choose. A Rust port of the hot loops is considered only if a
   profile shows a bottleneck that caching and IF97 cannot fix.

## Suggested order
A0, A1, B1-B3, C1, C2, C3, B4, B5, D1, D2, D3, F1/F2 (as soon as I give references),
D4, D5, E1-E3, F3, C4, C5, B6, G1, G2, G3, F4.
Re-run the full sweep and maps after C1-C3 and after D1/D2 (results change): never reuse
exported maps across physics changes (they carry the git commit and model versions).

## Notes (suivi)

- unify w root finding on _roots.find_log_roots; separate commit, tolerance test, golden check, iteration-count diagnostics change (steam_jet_single still uses its own bracket-doubling + bisection; see docs/ejector_model.md §6).
site generator: Material for MkDocs is out of maintenance since 2026-11; target Zensical (pre-1.0, pin and re-evaluate); fallback Material 9.7.7 frozen
- explicit CRITERION_DIRECTION table in criteria/ with a test that every criterion has an entry; select_best raises on an unknown criterion instead of inferring the direction from the column name.

## STATUS

Updated after every step. Values: `done`, `planned` (plan awaiting approval),
`in progress`, `open`.

| Step | Status | Commit(s) / note |
|---|---|---|
| A0 | done | c92e3f0, 1fbed01 (cycles, golden); units and contract in the two following commits |
| A1 | done | 9 commits, ebf0751..90b57d5: FastAPI v1 under /api/v1, offline maps builder, golden HTTP + OpenAPI |
| B1 | done | frontend skeleton: canvas from API graph, panels, store with stale-response guard, Vitest, contract smoke |
| B2 | done | integrated in a13aaf2..b5554f6 |
| B3 | done | integrated in a13aaf2..b5554f6 |
| B4 | done | integrated in a13aaf2..b5554f6 |
| B5 | done | integrated in a13aaf2..b5554f6 |
| B6 | open | |
| C1 | open | |
| C2 | open | |
| C3 | open | |
| C4 | open | |
| C5 | open | |
| D1 | open | |
| D2 | open | |
| D3 | open | |
| D4 | open | |
| D5 | open | |
| E1 | open | |
| E2 | open | |
| E3 | open | |
| E4 | out of scope | unless requested |
| F1 | open | needs references from the user |
| F2 | open | needs references from the user |
| F3 | open | |
| F4 | open | only after D2 |
| G1 | open | |
| G2 | open | |
| G3 | open | |
