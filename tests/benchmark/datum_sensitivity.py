"""Model check: how many Binh Quoi edges would the depth model flood, per datum offset.

H_water(e) = max(0, tide - (z_EGM2008(e) + offset)), with I_basin = 1 and no rain.
Offset converts EGM2008 to Hon Dau heights (main value -0.89 m, uncalibrated).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from smartroute.routing import graph_builder  # noqa: E402
from smartroute.routing.types import Vehicle  # noqa: E402

GRAPH = ROOT / "data/graphs/elevation/binh_thanh.graphml.gz"


def main(path: str) -> None:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    streets = set(spec["ground_truth"]["streets"])
    dc = spec["datum_check"]
    graph = graph_builder.load_graph(GRAPH)
    edges = [d for _, _, _, d in graph.edges(keys=True, data=True)
             if (d.get("name") if isinstance(d.get("name"), str) else "") in streets]
    with_z = [d for d in edges if isinstance(d.get("road_elevation_m"), (int, float))
              and d["road_elevation_m"] > 0]
    total_len = sum(d["length"] for d in with_z)
    rows = []
    for off in dc["offset_sweep_m"]:
        depth = [(max(0.0, dc["tide_m"] - (d["road_elevation_m"] + off)), d["length"]) for d in with_z]
        row = {"offset_m": off, "edges": len(with_z),
               "flooded_edges(>0.05m)": sum(1 for h, _ in depth if h > 0.05),
               "flooded_len_pct": round(100 * sum(l for h, l in depth if h > 0.05) / total_len, 1),
               "max_depth_m": round(max(h for h, _ in depth), 2)}
        for v in Vehicle:
            row[f"blocked_{v.value}"] = sum(1 for h, _ in depth if h > v.h_safe)
        rows.append(row)
    out = ROOT / "tests/evaluation_results" / f"{spec['id']}_datum_sensitivity.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"edges named {sorted(streets)}: {len(edges)}, with elevation: {len(with_z)}")
    for r in rows:
        print(r)
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv[1])
