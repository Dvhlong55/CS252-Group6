"""Generate truthful Mermaid sources and render with a pinned local bundle."""

import argparse
import ast
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[4]
REPORT = Path(__file__).resolve().parent.parent
DIAGRAMS = REPORT / "diagrams"
SOURCES = {
    "c4_context": """flowchart LR
  Driver["Driver / student"] -->|route request| SmartRoute["SmartRoute\ncontext-aware routing"]
  OSM["OpenStreetMap\nroad data"] -->|explicit acquisition| SmartRoute
  DEM["FABDEM\nterrain raster"] -->|offline crop| SmartRoute
  M5["M5 flood predictor\nPhạm Tiến Dũng"] -->|depth contract| SmartRoute
  Signal["Signal module\nTrần Đức Toàn"] -->|delay contract| SmartRoute
  Hazard["Hazard overlay\nLê Quang Nguyên Phúc"] -->|validated reports| SmartRoute
  Clearance["Vehicle clearance\nPhạm Trung Duy"] -->|H_safe| SmartRoute
  SmartRoute --> UI["Integrated UI\nĐỗ Viết Hoàng Long"]
  SmartRoute --> Evaluation["Evaluation scenarios\nĐặng Thanh Toàn"]
  classDef core fill:#e7f5ef,stroke:#087f5b,stroke-width:2px
  class SmartRoute core
""",
    "c4_container": """flowchart TB
  OSM["Retained OSM response"] --> Builder["graph_builder.py + boundary.py"]
  Builder --> Cache[("Compressed graph cache")]
  Cache --> API["api.plan_route"]
  Viewer["Lab04 app.py"] --> API
  CLI["cli.py"] --> API
  API --> Costs["costs.py / temporal.py"]
  API --> Search["search.py\nDijkstra / A*"]
  Costs --> Search
  Search --> Verify["verify.py"]
  Verify --> Result["types.RouteResult"]
  Result --> Render["render.py + Streamlit/Folium"]
  API --> Alt["alternatives.py"]
  Alt --> Verify
  Cache --> Elevation["elevation.py"]
  FABDEM[("FABDEM raster + provenance")] --> Elevation
  Elevation --> RoadInput["M5 RoadInput export"]
""",
    "use_case": """flowchart LR
  Driver["Driver / student"] --> Plan(["Plan route"])
  Driver --> Compare(["Compare vehicles"])
  Driver --> Hazard(["Apply simulated hazard"])
  Teammate["Teammate module"] --> API(["Consume verified RouteResult"])
  Teammate --> Export(["Read elevation export"])
  Developer["Developer"] --> Rebuild(["Rebuild graph explicitly"])
  Developer --> Verify(["Reproduce quality evidence"])
  Plan --> API
  Compare --> Plan
  Hazard --> Plan
""",
    "activity_plan_route": """flowchart TD
  Start(["Request"]) --> Validate["Validate model, vehicle, departure and locations"]
  Validate --> Valid{"Valid inputs?"}
  Valid -->|No| Invalid(["INVALID_INPUT"])
  Valid -->|Yes| Graph["Load or accept graph, snap endpoints"]
  Graph --> Snapshot["Resolve integrations and snapshot / FIFO cost"]
  Snapshot --> Search["Dijkstra or A* expansion"]
  Search --> Cost{"Edge cost finite?"}
  Cost -->|No| Prune["Prune infinity edge"]
  Prune --> Search
  Cost -->|Yes| Relax["Relax eligible keyed edge"]
  Relax --> Found{"Target reached?"}
  Found -->|Continue| Search
  Found -->|No reachable target| NoRoute(["NO_SAFE_ROUTE"])
  Found -->|Yes| Check["Independent arrival-time verification"]
  Check --> Safe{"Accepted?"}
  Safe -->|No| NoRoute
  Safe -->|Yes| Alternatives["Search and verify snapshot alternatives"]
  Alternatives --> Success(["OK or DEGRADED_DATA"])
""",
    "sequence_viewer": """sequenceDiagram
  actor User
  participant App as app.py
  participant API as api.plan_route
  participant Search as search.py
  participant Verify as verify.py
  participant Render as render.py
  User->>App: Select OD, vehicle, model, hazard, departure
  App->>API: Public request with cached graph
  API->>API: Validate and create snapshot / FIFO cost
  API->>Search: astar() or dijkstra()
  Search-->>API: Candidate or unavailable route
  API->>Verify: Independent arrival-time traversal
  Verify-->>API: Accepted result or NO_SAFE_ROUTE
  opt Accepted snapshot route
    API->>API: Search and verify alternatives
  end
  API-->>App: RouteResult
  App->>Render: Format metrics and build map
  Render-->>App: Offline geometry and display strings
  App-->>User: Status, route, metrics and explanation
""",
    "state_route_status": """stateDiagram-v2
  [*] --> Normal
  Normal --> Penalised: 0.05 <= H <= H_safe
  Penalised --> Normal: H < 0.05
  Normal --> Impassable: H > H_safe or H > 0.50
  Penalised --> Impassable: H > H_safe or H > 0.50
  Impassable --> Penalised: New report within clearance
  Impassable --> Normal: New report below 0.05
  Normal --> Closed: CLOSED flag
  Penalised --> Closed: CLOSED flag
  Impassable --> Closed: CLOSED flag
  Closed --> Normal: Explicit feed removal
  note right of Closed
    CLOSED persists through TTL / decay.
    State depicts overlay policy at a sample time.
  end note
  note left of Impassable
    Infinity is pruned by search.
    V3 snapshots at departure.
    Verifier rechecks at arrival.
  end note
""",
}


def write_sources():
    DIAGRAMS.mkdir(parents=True, exist_ok=True)
    for name, source in SOURCES.items():
        (DIAGRAMS / f"{name}.mmd").write_text(source)
    modules = {p.stem: p for p in (ROOT / "src/smartroute/routing").glob("*.py")}
    imports = []
    for name, path in sorted(modules.items()):
        for node in ast.walk(ast.parse(path.read_text())):
            if (
                isinstance(node, ast.ImportFrom)
                and node.level == 1
                and node.module in modules
            ):
                imports.append((name, node.module))
    imports = sorted(set(imports))
    lines = ["flowchart LR"] + [f'  {name}["{name}.py"]' for name in modules]
    lines += [f"  {source} --> {target}" for source, target in imports]
    (DIAGRAMS / "package.mmd").write_text("\n".join(lines) + "\n")
    (REPORT / "evidence/module_imports.json").write_text(
        json.dumps(imports, indent=2) + "\n"
    )


def render(bundle):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1600, "height": 1200}, device_scale_factor=2
        )
        for source in sorted(DIAGRAMS.glob("*.mmd")):
            page.set_content(
                '<html><body style="margin:20px;background:white"><div id="diagram"></div></body></html>'
            )
            page.add_script_tag(path=str(bundle))
            svg = page.evaluate(
                """async (source) => {
              mermaid.initialize({startOnLoad:false,securityLevel:'strict',theme:'base',
                themeVariables:{fontFamily:'Arial',primaryColor:'#eef4fa',primaryTextColor:'#16324f',lineColor:'#607d8b'},
                flowchart:{htmlLabels:false,curve:'linear'},sequence:{useMaxWidth:false}});
              const result=await mermaid.render('rendered',source);
              document.getElementById('diagram').innerHTML=result.svg;
              return result.svg;
            }""",
                source.read_text(),
            )
            source.with_suffix(".svg").write_text(svg)
            page.locator("#diagram svg").screenshot(
                path=str(source.with_suffix(".png"))
            )
            print(source.name, "rendered")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--bundle",
        type=Path,
        default=ROOT / ".cache/lab04/mermaid/node_modules/mermaid/dist/mermaid.min.js",
    )
    args = parser.parse_args()
    write_sources()
    render(args.bundle)
