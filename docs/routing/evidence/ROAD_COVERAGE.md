# Fresh road coverage, 2 November 2026

The unchanged GADM district is the measurement boundary. Its 400 m acquisition
mask is unchanged too. SHA-256 of the GeoJSON is
`dbaa4c9c741ae307315bea0575c57c8f103929c824a62214c34015be25b09783`.

## Acquisition and retained evidence

Overpass status calls failed (DE HTTP 406/502, Kumi timeout); direct interpreter
probes also failed. The user explicitly authorized a different acquisition path.
The official OSM map API succeeded. [Manifest](../../../data/graphs/osm_20261102/manifest.json)
records every bounding-box URL, request start, download completion, server Date,
generator, uncompressed SHA-256 and retained gzip SHA-256. The 19 sequential
requests ran on 2026-11-02, approximately 06:45–06:46 UTC, with connect/read
timeouts of 10/45 seconds. Their overlapping tiles cover the entire existing
acquisition mask. Responses contain full ways and referenced nodes; replay
rejects missing nodes, conflicting versions, changed filters or changed boundary.
These are live map API reads, not an atomic planet snapshot. No conflicting
element versions were found during this acquisition.

All raw responses are committed under `data/graphs/osm_20261102/`, compressed
losslessly. © OpenStreetMap contributors, ODbL 1.0; the original attribution is
retained in each XML response. OSMnx 2.1.1 builds both outputs sequentially.
`fresh_graphs.py` never uses `.cache/osmnx`: it converts validated raw XML into
the builder's explicit `response_path`. This bypasses the builder's enabled
OSMnx HTTP cache. The existing truncation, simplification, largest SCC,
access attributes, speeds and routing semantics are unchanged.

The manual G-B build was real: its raw response has OSM base timestamp
`2026-11-02T06:20:02Z`, and its cache filename matches the reconstructed full
polygon/motorbike query hash `965d2104ca5114b8dd0173b535a3076e01160b3e`.
It was preserved locally before replacement. Both final tracks nevertheless
use the newly retained map API acquisition, with independently recorded request
times and checksums. No claim of freshness relies only on a file modification time.

## Denominator, numerator and eligibility

For each track, apply its existing Overpass filter verbatim to **all raw ways**.
The exact filters are recorded in the manifest and graph metadata. G-B uses
`MOTORBIKE_FILTER`; G-A uses OSMnx's established `drive` filter. In particular,
G-B includes service roads, while G-A excludes service highways and its existing
service subtypes. G-A includes motorway highways. Existing access and vehicle
predicates remain identical. A motorcar restriction on G-B still affects
`car_ok`, not membership in its scooter-oriented topology denominator.

1. Reconstruct each eligible way from every raw referenced node. Project its
   full geometry and the GADM polygon to **WGS84 / UTM zone 48N, EPSG:32648**.
2. Intersect each projected way with the district polygon, **not the buffer**.
   The denominator is the metric length of the geometric union of all these
   lines. Disconnected, SCC-discarded, unmatched and boundary-trimmed ways stay
   in this denominator. Neither graph membership nor routability selects it.
3. Match graph geometry only when its OSM way ID matches the raw way ID,
   including each ID in simplified multi-way edges. Intersect the clipped raw
   line with matching graph geometry buffered by **0.05 m**, with flat end caps.
   This tolerance accommodates numerical geometry error; unrelated nearby
   roads cannot match because way identity is also required.
4. The numerator is the length of the union of these matched raw line portions.
   Coverage is `100 × numerator / denominator`. Unions count coincident physical
   geometry once, including opposite directed edges. Distinct carriageways
   with distinct geometry retain their physical lengths. Projected geometric
   metres are used, not routing-cost lengths or degree lengths.

[Per-way G-A](road_length_G-A.csv) and [per-way G-B](road_length_G-B.csv) retain
raw, matched and missing lengths for investigation. Their sums can exceed the
aggregate union where ways overlap. The aggregate CSV is authoritative for
physical length. Missing linework remains red in [the inspected figure](graph_extent.png).
SCC retention and node-based mask truncation can remove eligible raw portions;
this work does not relax either operation to obtain a pass.

## Results and baseline

[Aggregate results](road_length_coverage.csv) compare the actual graphs at
`31035f1` with the final graphs, against the **same freshly acquired raw ways**,
same polygon, same filters and same measurement. Baseline graphs and existing
KPI CSVs are retained in [round2_before_refresh](round2_before_refresh/manifest.json).
This is a controlled coverage comparison, not a claim about causal ETA gains.

| Track | Before % | After covered m | Eligible m | After % | Missing m |
|---|---:|---:|---:|---:|---:|
| G-A | 88.139984 | 255249.716547 | 266726.604106 | 95.697134 | 11476.887559 |
| G-B | 90.745885 | 452179.116929 | 464394.300464 | 97.369653 | 12215.183534 |

Both exceed the unchanged 95% requirement. The supplied approximate Thanh Đa
box, 10.815–10.830 N / 106.720–106.735 E, intersected with GADM, contains
147 G-A and 221 G-B nodes. **The baseline already contained those nodes**;
that coarse check alone cannot prove the far-east repair. A stronger check
inside GADM, east of 106.743 E and north of 10.815 N, has **0→71 G-A nodes**
and **0→191 G-B nodes**. Together with the physical-length measurement and
map, this supports closing the stale-footprint Thanh Đa gap. It does not claim
100% road coverage, surveyed completeness, or independent river-water validation.

## Reproduction

From the repository root, with no network:

```bash
.venv/bin/python benchmarks/routing/fresh_graphs.py --rebuild
.venv/bin/python benchmarks/routing/road_coverage.py
.venv/bin/python -m pytest tests/routing/test_road_coverage.py -q
```

Rebuilding regenerates GraphML timestamps/gzip bytes; compare semantic graph
content and measurements, not byte identity across rebuilds. Raw response
checksums must always match. For another live acquisition, use `--acquire
--rebuild --evidence data/graphs/osm_NEW_DATE` and retain that new evidence;
the downloader refuses to overwrite an existing acquisition directory.
Offline tests recompute both tracks from raw evidence, assert the 95% threshold
and peninsula presence, and check missing-road and reverse-edge controls.
