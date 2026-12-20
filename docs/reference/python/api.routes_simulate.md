# api.routes_simulate

Module : `backend/api/routes_simulate.py`

<!-- GENERATED:begin -->
## `def post_graph(request: Request, body: GraphRequest) -> GraphOut`

Circuit graph of a topology for the given parameters (no simulation).

## `async def post_simulate(request: Request, response: Response, body: SimulateRequest) -> SimulateResponse`

Run one cycle; optionally evaluate the comparison criteria.

## `async def post_compare(request: Request, body: CompareRequest) -> CompareResponse`

Run several topologies at the same conditions (no ranking).
<!-- GENERATED:end -->
