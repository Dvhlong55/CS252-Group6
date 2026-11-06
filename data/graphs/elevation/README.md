# Graphs with FABDEM terrain estimates

`binh_thanh` is G-B (motorbike); `binh_thanh_drive` is G-A (car).

- `*.graphml.gz` + `*.meta.json`: load with `smartroute.routing.graph_builder.load_graph`.
- `*.road_input.json.gz`: gzip JSON, teammate's RoadInput v1.0 contract.
- `*.elevation.csv.gz`: edge IDs and elevation/provenance columns; blank heights mean missing.
- `summary.json`: coverage, ranges and output checksums.

`road_elevation_m` equals `z_e_m` in the enriched graph: the minimum sampled
terrain height along the centerline, **estimated**, in metres above **EGM2008**.
It is not a surveyed road height. Bridges and tunnels have no road-height value.
No conversion to the tide gauges' datum has been applied. The default routing
cache still refers to the original graph; load these paths explicitly.

See [method, usage, limitations and attribution](../../../docs/routing/ELEVATION.md).
Source raster and its license are in [data/elevation](../../elevation/).
FABDEM-derived elevations are CC BY-NC-SA 4.0; the OSM graph retains
© OpenStreetMap contributors, ODbL 1.0. Keep both attributions with redistribution.
