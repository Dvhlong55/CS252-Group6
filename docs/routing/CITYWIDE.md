# City-wide routing (HCMC urban core + Thủ Đức)

## Extent

`hcmc` = union of the 19 GADM 4.1 level-2 units of pre-2025-merger HCMC:
Quận 1–12, Bình Thạnh, Gò Vấp, Phú Nhuận, Tân Bình, Tân Phú, Bình Tân and
Thủ Đức city (GADM lists former Quận 2, Quận 9 and Thủ Đức separately).
494.1 km² (EPSG:32648), plus a 400 m acquisition buffer
(`data/graphs/hcmc_boundary.geojson`). Bình Chánh, Củ Chi, Hóc Môn, Nhà Bè and
Cần Giờ are outside it.

Areas live in `src/smartroute/routing/areas.py`. The server's routing graph is
`SMARTROUTE_ROUTING_AREA` (`hcmc` | `binh_thanh`), defaulting to `hcmc` when
`data/graphs/hcmc.graphml.gz` exists. `boundary.validate_boundary` bounds are
per area (pilot 18–23 km², city 450–540 km²).

## Data acquisition

Overpass was the intended source (`graph_builder --build --area hcmc`), but on
2026-12-01 every public mirror failed from this network: overpass-api.de,
kumi, osm.jp, openstreetmap.ru, nchc returned proxy 502/timeouts, mail.ru
presented a self-signed certificate, and overpass.private.coffee answered a
count query once and then timed out / 429 on every road query. The graph was
therefore cut from the Geofabrik Vietnam extract:

```
curl -LO https://download.geofabrik.de/asia/vietnam-latest.osm.pbf   # 334,817,771 B, md5 fc2e834c…, Last-Modified 2026-11-30 23:58 GMT
PYTHONPATH=src python -m smartroute.routing.pbf_extract --pbf vietnam-latest.osm.pbf --area hcmc --track G-B --output .cache/osm_hcmc/hcmc_G-B.json.gz
PYTHONPATH=src python -m smartroute.routing.graph_builder --build --area hcmc --track G-B --from-osm-response .cache/osm_hcmc/hcmc_G-B.json.gz
# same two commands with --track G-A for data/graphs/hcmc_drive.graphml.gz
```

`pbf_extract` reads the PBF wire format with NumPy (no osmium), applies the same
tag filters as the Overpass queries (G-B motorbike filter, G-A OSMnx `drive`)
and writes an Overpass-shaped JSON that goes through the unchanged OSMnx
create → truncate(polygon) → simplify → preprocess path. ~45 s per track.
The PBF SHA-256 and extraction counts are recorded in `hcmc*.meta.json`.

Cross-check with the pilot: of the 21,928 edges of `binh_thanh.graphml.gz`,
21,740 (99.1 %) have the same `(u, v, key)` in the city graph, and 7,519 of
7,532 in-district nodes are present. Data keyed by pilot edge id (M5 flood
depths, FABDEM terrain CSV) therefore still applies inside Bình Thạnh.

## Size, memory, latency

`benchmarks/routing/area_scaling.py` (50 seeded OD pairs per area, min of 3,
search only unless stated; Apple Silicon laptop, Python 3.11):

| area | nodes | edges | gz MiB | load s | RSS after load | A* p50 / p95 ms | Dijkstra p50 / p95 ms | plan_route p50 / p95 ms | OD crow p50 |
|---|---|---|---|---|---|---|---|---|---|
| binh_thanh | 9,654 | 21,928 | 1.45 | 0.8 | 401 MiB | 30 / 63 | 32 / 56 | 34 / 66 | 2.7 km |
| hcmc | 146,954 | 330,998 | 22.1 | 14.2 | 3,112 MiB | 488 / 1,144 | 605 / 1,101 | 573 / 1,280 | 10.4 km |

City trips of ≤ 7 km crow-fly (p50 4.8 km): plan_route p50 124 ms, p95 361 ms.
Drive graph (G-A): 73,880 nodes, 163,074 edges, 11.6 MiB.

Memory is the main cost: the networkx graph with shapely geometries holds
~2.9 GB resident (vs ~180 MB for the pilot). Hosts with < 4 GB RAM should keep
`SMARTROUTE_ROUTING_AREA=binh_thanh` until the graph representation is slimmed.

Snapping no longer scans every node per request (it previously did, via
`ox.distance.nearest_nodes` plus a Python fallback scan): `api._nodes_near`
caches a KD-tree per graph and returns exact great-circle distances within
the 300 m snap limit, so results are unchanged.

## What is city-wide vs still pilot-only

City-wide: offline A*/Dijkstra, snapping, verifier/reroute, alternatives,
signals (OSM `traffic_signals`), underpass warnings (extracted from the loaded
graph's tags; `run_underpass.py --area hcmc`), demo flood zone logic (geometric),
map initial view (`/api/v1/routing/area`), OSRM fallback for points outside.

Pilot-only (degrade to "no data" elsewhere, never crash):
- FABDEM elevation: DEM crop covers Bình Thạnh only; edges elsewhere have no
  `road_elevation_m`. The source tile N10E106 covers the whole city, so a city
  crop is feasible with `benchmarks/routing/acquire_elevation.py` (ZIP range
  request) + `python -m smartroute.routing.elevation --area hcmc`.
- M5 flood forecast (`binh_thanh` RoadInput): depths are merged by edge id and
  only exist for pilot edges. `configs/areas/hcmc_m2.json` exists but has no
  `hcmc.road_input.json.gz` export yet.
- Browser/offline PWA snapshot (`data/graph_compact.json`, embedded in
  `smartroute_demo.html`), precomputed routes, Webster mega-intersections,
  V_hub transfer hubs, street resolver, Google Maps ground truth.
