## Project
Interactive comparison platform for refrigeration cycles using WATER (R718) as
refrigerant, aimed at industrial cooling and datacenter cooling. It has:
- a Python physics core (package `r718_cycles`) built on CoolProp,
- a FastAPI backend exposing the cycles,
- a React + TypeScript frontend with a node canvas (React Flow) showing the whole
  circuit, editable parameters, and live results/comparison.

## Hard rules
1. Work in SMALL steps. Do only the step I ask for. Stop and report after each step.
2. After each step: run the tests, show the result, list assumptions and open questions.
3. Never invent literature values (efficiencies, correlations, published COPs).
   Mark them `# TODO: verify source`. Do not cite papers you are not sure exist.
4. SI units internally (K, Pa, J/kg, kg/s, W). Convert only for display.
5. Never hide a failed computation behind a default number. Return a status
   (`ok`, `not_converged`, `infeasible`, `out_of_domain`) plus a reason.
6. Every component documents its assumptions in its docstring.
7. Every cycle is a function with the same signature and the same Result structure,
   registered in a TOPOLOGIES registry. Adding a cycle must not require editing
   the API or the frontend logic.
8. Mass and energy balances must close (tolerance 1e-6) in tests.
9. If a physics choice is ambiguous, ASK before coding.
10. Files must stay under 300 lines of CODE, counted without blank lines,
    comments and docstrings, and typed (type hints in Python, strict TS).
11. State points of every cycle are numbered contiguously from 1 to N, with the
    loop order documented in the module docstring. State point ids are part of
    the JSON contract.
12. cop_basis is 'electric', 'thermal' or 'hybrid'. COPs of different bases are
    never ranked against each other; cross-cycle comparison goes through
    criteria/. Parameters that are not literature values (reference
    temperature, primary-energy factors, tip speed, work coefficient) are
    required inputs, never defaults; fixtures are marked
    `# TODO: verify source`.
13. The frontend never hard-codes circuit drawings: the canvas renders only the
    graph served by the backend (nodes, edges, state roles).
14. Never display a numeric result when status != ok: show the status and the
    reason only.
15. All unit conversions live in frontend/src/units.ts; components never convert
    inline.
16. Code comments, docstrings and documentation under docs/ are written in
    French; identifiers and contract keys stay in English. Comments explain WHY
    and refer to equation labels of the model documents (for example (E6)),
    not just WHAT the line does.

## Tech stack
- Backend: Python 3.11+, CoolProp, NumPy, SciPy, FastAPI, pydantic, pytest, uvicorn.
- Frontend: Vite + React + TypeScript, React Flow (@xyflow/react), Plotly or ECharts,
  Zustand for state.
- Repo layout:
  ```
  backend/r718_cycles/   (props, components, cycles, criteria, optimization)
  backend/api/           (FastAPI app, schemas)
  backend/tests/
  frontend/src/
  ```

## Water-specific facts to respect
- Very low pressures (about 1 kPa at 5 C), huge specific volume: the suction
  volume flow per kW of cooling is the sizing quantity for the compressor.
- Flash after isenthalpic expansion yields very little vapor: an ejector used as
  an expansion device is expected to bring little gain. Verify with computation,
  do not assume.
- Check CoolProp validity near the triple point and wrap every call in error handling.
- COP of electric cycles (compression) and thermal cycles (steam ejector,
  absorption) are NOT comparable directly. Always provide a common criterion
  (exergy efficiency or primary energy).

## Portability rules (future in-browser / Rust port)
- All fluid properties go through the `PropertyBackend` interface in `props.py`
  (methods: h, s, p, T, rho, quality from valid pairs). No other module may import
  CoolProp directly. Provide a CoolProp backend first; an IF97 backend and a
  tabulated backend may be added later.
- Components and cycles are pure functions: numeric inputs, numeric outputs, no I/O,
  no global state, no pandas/pymoo imports inside `components/` and `cycles/`.
- The JSON contract (Conditions, Result, graph()) is versioned and documented in
  `docs/contract.md`. The frontend must not assume the computation runs on a server.
- Provide a script `scripts/make_golden.py` that writes reference JSON outputs for a
  fixed set of conditions into `backend/tests/golden/`. Tests must compare against
  these files with explicit tolerances.
