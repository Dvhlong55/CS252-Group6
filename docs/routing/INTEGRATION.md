# Integrating Bảo's M2/M8 delivery

Install `pip install -r requirements.txt -e .` from the repository root. The
package is additive under src/smartroute, leaving existing teammate folders intact.

```python
from smartroute.routing import plan_route, Vehicle, RouteStatus
result = plan_route((10.8016, 106.7110), (10.7950, 106.7218),
                    1794479400.0, Vehicle.SCOOTER_AUTO, cost_model="V3")
```

Origin/destination accept OSM integer nodes or `(latitude, longitude)`. A snap
beyond 300 m is rejected. Departure is epoch seconds. `k_alternatives=0` isolates
best-route latency; default 2 also searches/validates alternatives. First call
loads the cache; call `api.default_graph()` during Streamlit app initialization.

## Long: Streamlit/Folium

```python
import folium
from streamlit_folium import st_folium
from smartroute.routing import plan_route, Vehicle, RouteStatus

result = plan_route(origin, destination, departure.timestamp(), vehicle,
                    overlay=hazard_overlay)
colors = {RouteStatus.OK: "green", RouteStatus.DEGRADED_DATA: "orange"}
m = folium.Map(location=origin, zoom_start=14, tiles=None)  # no internet required
# Bundle local raster/vector tiles separately if a basemap is required offline.
if result.status in colors:
    for alternative in result.alternatives:
        folium.PolyLine(alternative.coords, color="gray", weight=3,
                       tooltip=f"+{alternative.delta_eta_s:.0f} s").add_to(m)
    folium.PolyLine(result.coords, color=colors[result.status], weight=6).add_to(m)
    for edge, report in displayed_reports.items():  # your validated overlay view
        node = graph.nodes[edge[0]]
        folium.Marker([node["y"], node["x"]],
                      tooltip=f"Reported depth: {report.depth_m:.2f} m").add_to(m)
else:
    st.error("; ".join(result.explanation) or result.status.value)
st_folium(m)
st.json(result.to_dict())
```

Import `streamlit as st` in the existing UI. UI libraries are deliberately not
added to the routing dependencies. Folium coords are `(lat, lon)`; GeoJSON
coordinates from `to_geojson()` are `[lon, lat]`. A zero-length trip is a GeoJSON
Point, an unavailable route has null geometry. Never draw an unavailable route.

## Thanh Toàn: scenarios and measurements

Pass an explicit graph, epoch, vehicle and versioned overlay. Read
`total_time_s`, `distance_m`, `breakdown`, `max_depth_m`,
`min_clearance_margin_m`, `nodes_expanded` and `latency_ms`. `to_dict()` excludes
observed latency for reproducible bytes; use `include_telemetry=True` when logging
performance. V1 minimizes `objective_cost` in metres; all ETA/arrival fields
remain seconds. V2/V3 minimize seconds. V1/V2 are hazard-unaware baseline models;
if an overlay is provided the independent verifier still rejects unsafe paths.
The benchmark may evaluate unverified baseline search candidates to quantify
critical encounters, but must never present these as verified public routes.

Reference V3 is labelled `V3[reference,snapshot]`: costs frozen at departure,
independent safety recheck at every actual arrival against the original overlay.
Its rolling speed is `V_base * C_traffic / Phi_water` in m/s. The traffic
factor follows a daily Gaussian around the nearest ICT rush-hour peak.
Peak times, width and minimum speed factor are configurable design assumptions.
`drive_s` is rolling time on a dry road at the current traffic speed.
`hazard_s` adds the extra rolling time from water drag and potholes. Signal waiting time
is added once, after transit. Depth strictly above vehicle clearance forbids the edge.
TTL/decay and changes in speed can be non-FIFO. The core callable search supports
true arrival-time functions only when FIFO/lower-bound assumptions hold.
Sampling is a diagnostic, not a mathematical proof for arbitrary functions.
A changed feed can make verification return NO_SAFE_ROUTE; the UI may request a
fresh route, but must not display the rejected candidate. No walking/waiting
strategy is implied when a road is closed.

### Pothole reports

Pass a state such as
`HazardState(depth_m=0, flags=frozenset({"POTHOLE"}), t_report=depart_at, pothole_diameter_m=0.50)`
in the overlay for the reported OSM edge. On a passable edge V3 and V3-TD add
`min(length_m, k * diameter_m) * max(0, 1 / crossing_speed_mps - 1 / real_speed_mps)`
seconds. The rolling speed already accounts for traffic and water. A 0.50 m pothole
on a 100 m edge at 10 m/s adds 1.5 s with the demo settings of k = 20 and
crossing speed = 4 m/s. A dry pothole report remains active until its overlay expiry.

The optional measured diameter takes precedence. For older reports, the configurable
diameter estimates are 0.20 m for LOW, 0.50 m for MEDIUM and 0.80 m for HIGH or
CRITICAL. Missing or unrecognized severity uses MEDIUM. These are simulation
assumptions. Water depth stays in `depth_m`.

## Teammate bridges

No teammate implementation branches were published at reconnaissance. Supply
these opt-in bridges, or call the lower-level search with an explicit callable:

| Bridge export | Contract |
|---|---|
| smartroute_integrations.weff.W_eff | `(edge, data, epoch_s, vehicle) -> (seconds, CostBreakdown)` |
| smartroute_integrations.signal.signal_delay | `(R_s, G_s, CF) -> seconds` |
| smartroute_integrations.overlay.overlay | `.get((u,v,key), epoch_s) -> HazardState or None`; `.is_stale(epoch_s)` |
| smartroute_integrations.clearance.H_SAFE | string vehicle enum names -> agreed clearance metres |

Adapters validate cost lower bounds and clearance values. Missing bridges use
references; broken imports in installed bridges propagate instead of hiding bugs.
`DictOverlay` is a replay/test stub, not an ingestion system or crowd consensus.
`CLOSED` survives TTL/decay; removing it requires explicit feed intervention.
The historical base caches have no elevation. The new
[FABDEM derivatives](ELEVATION.md) in `data/graphs/elevation/` provide
`road_elevation_m`/`z_e_m` terrain estimates in EGM2008, plus RoadInput v1.0
exports for M5. Bridges/tunnels and missing samples remain unavailable. A
validated gauge-datum conversion is still required; missing is never zero.

## Optional V3-TD forecast mode
Use `cost_model="V3-TD"` and `temporal.ForecastOverlay({edge: [(epoch, HazardState(depth)), (later, None)]})`.
Forecast steps are immutable and right-continuous; None removes the forecast state.
Traffic is sampled at departure and at each subsequent whole hour to preserve
the piecewise-constant model between traffic and flood forecast changes.
The monotone upper envelope evaluates costs at estimated edge arrival. Its exact
formula and FIFO proof are in temporal.py. A forbidden interval stays forbidden
within the two-hour request horizon; a fresh request may reopen a receded edge.
Beyond the horizon the model fails closed. Arbitrary decaying/TTL overlays and
time-dependent W_eff bridges require a declared breakpoint contract first.
TD returns only the verified best route; penalty alternatives remain snapshot-only.
All existing bridge names and snapshot defaults remain valid. This mode models
edge-entry depth, not a hydrodynamic guarantee throughout edge traversal.
