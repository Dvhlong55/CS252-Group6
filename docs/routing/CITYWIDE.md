# City-wide routing in Ho Chi Minh City

## Extent

The `hcmc` acquisition covers 19 former GADM 4.1 level-2 units. These are Quận 1–12, Bình Thạnh, Gò Vấp, Phú Nhuận, Tân Bình, Tân Phú, Bình Tân and the former Thủ Đức district. GADM lists the three constituents of today's Thủ Đức city separately as Quận 2, Quận 9 and Thủ Đức. The union covers 494.08 km² in EPSG:32648. The road acquisition polygon adds a 400 m buffer. Bình Chánh, Củ Chi, Hóc Môn, Nhà Bè and Cần Giờ are outside the administrative union.

The named areas, graph paths, startup selection and map views are defined in `src/smartroute/routing/areas.py`. Select a graph explicitly with `SMARTROUTE_ROUTING_AREA=hcmc` or `SMARTROUTE_ROUTING_AREA=binh_thanh`.

The server selects the graph before allocating it. It checks the smaller of the host RAM, any finite Linux cgroup cap, and the optional `SMARTROUTE_MEMORY_LIMIT_MIB` setting. Below 5,120 MiB a city request selects the pilot and logs the reason. Below 1,024 MiB the demo launcher exits with the required budgets. These are conservative process budgets. One deployment replica runs one Python process. The actual service allocation is configured in the hosting dashboard.

Routing caches the pilot's geographic BallTree per graph, including its coincident-node tie order. City coordinate endpoints must fall in the administrative polygon. The graph still includes acquisition-buffer roads for through travel. Run `python run_web.py --host 127.0.0.1 --port 8000` and check `/api/v1/routing/area` for the effective area.

## Rebuild the city graphs

The shipped city caches use the public **Geofabrik Vietnam extract dated 2026-11-30**. The dated file has 334,817,771 bytes and SHA-256 `653e990a4bc5315c7507e4350d67c6792b57d1bf6ab7e74d945926f780d385e7`. The rolling `vietnam-latest` URL changes over time. Run the following from the repository root with the project dependencies installed. The output directory holds the PBF, both extracted responses, graphs and metadata.

```sh
set -eu
out=.cache/osm_hcmc/rebuild
mkdir -p "$out"
curl --fail --location https://download.geofabrik.de/asia/vietnam-261130.osm.pbf \
    --output "$out/vietnam-261130.osm.pbf"
printf '%s  %s\n' 653e990a4bc5315c7507e4350d67c6792b57d1bf6ab7e74d945926f780d385e7 \
    "$out/vietnam-261130.osm.pbf" | shasum -a 256 -c -

for track in G-B G-A; do
    stem=hcmc
    if [ "$track" = G-A ]; then stem=hcmc_drive; fi
    PYTHONPATH=src .venv/bin/python -m smartroute.routing.pbf_extract \
        --pbf "$out/vietnam-261130.osm.pbf" --area hcmc --track "$track" \
        --output "$out/hcmc_$track.json.gz"
    PYTHONPATH=src .venv/bin/python -m smartroute.routing.graph_builder \
        --build --area hcmc --track "$track" --from-osm-response "$out/hcmc_$track.json.gz" \
        --output "$out/$stem.graphml.gz"
done
```

For a fully offline replay of the original saved responses, use `.cache/osm_hcmc/hcmc_G-B.json.gz` and `.cache/osm_hcmc/hcmc_G-A.json.gz` as the two `--from-osm-response` inputs. Their compressed SHA-256 values are recorded as `network_source_sha256` in the corresponding shipped `.meta.json` files. The local response cache is gitignored. Fresh extracts carry fresh acquisition timestamps. To compare two graphs, match node IDs and coordinates, directed `(u, v, key)` edge identities, geometry and attributes. OSMnx can serialize a set of merged way-tag values in different orders across processes.

The reader supports raw and zlib PBF blobs with dense nodes. It uses the acquisition polygon, including its boundary, and keeps the original OSM way IDs and ordered node references needed by the OSMnx truncation step. It applies the G-B motorbike filter or the G-A drive filter, then OSMnx creates, truncates and simplifies the graph. Preprocessing retains the largest strongly connected component. Overpass live capture is available with `--build --save-osm-response PATH` and records its area, track, eligibility filter, query count, timestamps and source. Public mirrors timed out or refused the original city acquisition.

| Track | Selected raw ways | Referenced nodes | Final nodes | Directed edges | Shipped gzip |
|---|---:|---:|---:|---:|---:|
| G-B motorbike | 94,286 | 348,881 | 146,954 | 330,998 | 22.13 MiB |
| G-A drive | 49,616 | 216,083 | 73,880 | 163,074 | 11.60 MiB |

## Comparison with the pilot

The shipped Bình Thạnh graphs use the **2026-11-02** OSM map-API tile snapshot. Cutting the **2026-11-30** country PBF against the same pilot acquisition polygon produces 9,670 nodes and 21,958 edges for G-B, and 3,173 nodes and 7,003 edges for G-A. The shipped pilot graphs contain 9,654/21,928 and 3,160/6,979 respectively. The same-mask comparison retains 21,860 motorbike and 6,955 drive edge IDs.

Changing both date and extent to the city graph retains 21,740 of 21,928 pilot motorbike edge IDs and 6,919 of 6,979 drive IDs. The 188 and 60 missing IDs all have entries in the pilot M5 and numeric terrain files. A retained ID enables a direct join. Changed IDs require independently verified geometry correspondence or explicit reporting of missing coverage.

## Historical latency and memory measurements

`benchmarks/routing/area_scaling.py` measured 50 seeded pairs from each scooter public core, departing 2026-11-21 17:30 ICT. Each timing is the minimum of three repeats and the facade used coordinates with `k_alternatives=0`. The RSS column is the process **peak** through graph loading. These are the recorded results of the original experiment. [Raw measurements](../../tests/evaluation_results/citywide/area_scaling.json)

| Area | Load s | Peak through load, MiB | A* p50/p95, ms | Dijkstra p50/p95, ms | Facade p50/p95, ms |
|---|---:|---:|---:|---:|---:|
| Bình Thạnh | 0.83 | 400.8 | 30/63 | 32/56 | 34/66 |
| City | 14.22 | 3,111.6 | 488/1,144 | 605/1,101 | 573/1,280 |

## Data coverage

City-wide features include offline routing, snapping, alternatives, route verification, OSM traffic signals and underpass advisories. Run `python run_underpass.py list --area hcmc --graph motorbike` to inspect the graph evidence. A city cache refresh uses `python run_underpass.py refresh --area hcmc` and requires network access. Advisory tags describe mapped structures. Water depths require a separate source.

The original city GraphML files omit the source `layer` tag, which a fresh rebuild retains on 2,897 directed motorbike edges and 2,075 drive edges. For the two published GraphML checksums, SmartRoute restores the negative-layer-only advisories from `configs/hcmc_underpass_layers.json` on 133 motorbike edges and 33 drive edges. The configuration records the original PBF SHA-256, both response hashes, graph hashes and OSM attribution. The resulting 282 motorbike and 76 drive advisory edges match the rebuilt graphs. Pilot graphs have separate checksums and retain their 13 and 7 original advisory edges. [Frozen-graph corrections](../../configs/hcmc_underpass_layers.json)

The committed FABDEM crop, M5 RoadInput, browser graph (`data/graph_compact.json` and its embedded copy in `smartroute_demo.html`), precomputed routes, Webster mega-intersections, transfer hubs, street resolver and Google Maps ground truth cover the pilot. The map view reflects the selected server area. Outside the terrain crop, elevation is unavailable. A city elevation export writes its own `hcmc.summary.json` in the selected output directory. The current `hcmc_m2.json` configuration has no paired city RoadInput export in this release.

## Attribution

Roads and graph attributes derive from **© OpenStreetMap contributors**, distributed under the Open Data Commons Open Database License 1.0. Geofabrik prepared the Vietnam extract. Keep attribution and license information with the road data. [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) · [Geofabrik downloads and licensing](https://www.geofabrik.de/data/download.html)

The administrative union and acquisition mask derive from the GADM 4.1 Vietnam level-2 boundaries. GADM permits academic and other noncommercial use. Its terms require prior permission for redistribution of the boundary data or commercial use. [GADM Vietnam source](https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_VNM_2.json.zip) · [GADM license](https://gadm.org/license.html)
