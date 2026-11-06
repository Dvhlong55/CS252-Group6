"""Generate authentic Mermaid sources and render high-resolution PNG & SVG diagrams."""

import ast
import json
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches

PACKAGE = Path(__file__).resolve().parents[2]
ROOT = PACKAGE.parents[1]
REPORT = PACKAGE / "03_development_report"
DIAGRAMS = REPORT / "diagrams"
EVIDENCE = REPORT / "evidence"

SOURCES = {
    "c4_context": """flowchart LR
  Citizen["Citizen Reporter / Commuter\\n(Social media, crowdsourcing)"] -->|raw traffic text| Parser["M4 LLM Hazard Parser\\n(NLP extraction & geocoding)"]
  Authority["Municipal Traffic Authority\\n(Official broadcast)"] -->|emergency alert| Consensus["M4 Consensus Adapter\\n(Official bypass)"]
  M5["M5 Flood Predictor\\n(Phạm Tiến Dũng)"] -->|hydrology snapshot| Loader["M6 PhysicsFloodLoader\\n(Ground truth bootstrap)"]
  Parser --> Matcher["M4 Spatial Matcher\\n(Alley disambiguation)"]
  Matcher --> Consensus
  Consensus --> Overlay["M6 In-Memory Delta Overlay\\n(O(1) dynamic hash table)"]
  Loader --> Overlay
  Overlay -->|get(edge, t) contract| Router["M8 Routing Engine\\n(Nguyễn Thái Bảo)"]
  Overlay -->|proximity lookup| Alerts["M3 Traffic Alerts\\n(Trần Đức Toàn)"]
  Overlay --> UI["M9 Streamlit UI\\n(Đỗ Viết Hoàng Long)"]
  classDef core fill:#e7f5ef,stroke:#087f5b,stroke-width:2px
  class Parser,Overlay,Consensus,Matcher,Loader core
""",
    "c4_container": """flowchart TB
  Input["Raw Text Report (Vietnamese)"] --> Extractor["llm_extractor.py\\n(LLMHazardParser + Few-shot LUT)"]
  Extractor --> Resolver["street_resolver.py\\n(BinhThanhStreetResolver)"]
  Resolver --> Matcher["spatial_matcher.py\\n(SpatialHazardMatcher)"]
  Matcher --> Consensus["consensus_adapter.py\\n(ConsensusBridge + MockDuyFilter)"]
  Consensus --> Overlay["delta_overlay.py\\n(InMemoryDeltaOverlay)"]
  M5Snapshot["M5 edge_depths.json"] --> PhysicsLoader["delta_overlay.py\\n(PhysicsFloodLoader)"]
  PhysicsLoader --> Overlay
  Sensors["Phú An Gauge & Rain Telemetry"] --> SafetyHold["delta_overlay.py\\n(Environmental Safety Hold)"]
  SafetyHold --> Overlay
  Overlay --> Facade["__init__.py\\n(Public Facade)"]
""",
    "use_case": """flowchart LR
  Commuter["Commuter"] --> Report([Submit Hazard Report])
  Commuter --> View([Inspect Traffic Map])
  Official["Traffic Authority"] --> Broadcast([Broadcast Official Alert])
  Router["M8 Router"] --> Query([Query Dynamic Edge Hazard])
  Router --> Snapshot([Request FIFO Snapshot])
  M5System["M5 Hydrology"] --> LoadPhysics([Bootstrap Ground Truth])
  Admin["System Operator"] --> Purge([Trigger Memory Eviction])
  Report --> Match([Name-Guided Snapping])
  Match --> Quorum([Quorum Consensus Verification])
  Quorum --> Register([Commit to Delta Table])
  Broadcast --> Register
  LoadPhysics --> Register
""",
    "activity_hazard_ingestion": """flowchart TD
  Start([Raw Traffic Feed]) --> Parse[Extract Hazard Parameters via LLM / LUT]
  Parse --> HasGeo{Coordinates present?}
  HasGeo -->|No| Geocode[Lookup Canonical Street in BinhThanhStreetResolver]
  HasGeo -->|Yes| Snap[Project Coordinates to Nearest OSM Graph Edge]
  Geocode --> Snap
  Snap --> AlleyCheck{Candidate is alley vs main road?}
  AlleyCheck -->|Alley penalty| Disambiguate[Apply -25m Alley Penalty / +60m Street Bonus]
  AlleyCheck -->|Direct match| Disambiguate
  Disambiguate --> IsOfficial{Official Bulletin?}
  IsOfficial -->|Yes (Bypass)| Commit[Commit HazardState into InMemoryDeltaOverlay]
  IsOfficial -->|No| Quorum{Quorum N >= 2 within 50m & 5 min?}
  Quorum -->|No| Pending[Save to Pending Cluster Pool]
  Quorum -->|Yes| JointProb[Compute Joint Consensus Probability P]
  JointProb --> Commit
  Commit --> End([O(1) Live Query Available])
""",
    "sequence_overlay_update": """sequenceDiagram
  actor Citizen as Citizen / User
  participant Parser as LLMHazardParser
  participant Matcher as SpatialHazardMatcher
  participant Bridge as ConsensusBridge
  participant Overlay as InMemoryDeltaOverlay
  actor Router as M8 Router (Bảo)

  Citizen->>Parser: "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor"
  Parser->>Parser: Few-shot extraction (FLOOD, 0.50m, CRITICAL)
  Parser->>Matcher: snap_report(lat, lon, street_name)
  Matcher->>Matcher: Name-Guided Disambiguation (penalize alley, select arterial)
  Matcher-->>Parser: EdgeMatch((1001, 1002, 0), distance_m, confidence)
  Parser->>Bridge: ingest_report(parsed_report)
  Bridge->>Bridge: Spatio-temporal correlation (N >= 2 quorum)
  Bridge->>Overlay: register_hazard(verified_report)
  Overlay->>Overlay: Store in thread-safe table, set decay parameters
  Router->>Overlay: get((1001, 1002, 0), depart_time)
  Overlay-->>Router: HazardState(depth_m=decayed_depth, flags={'FLOOD', 'CLOSED'})
""",
    "state_hazard_lifecycle": """stateDiagram-v2
  [*] --> PENDING_CONSENSUS: Single report submitted (N = 1)
  PENDING_CONSENSUS --> PENDING_CONSENSUS: New report outside 50m / 5 min
  PENDING_CONSENSUS --> ACTIVE_HAZARD: Quorum reached (N >= 2)
  [*] --> ACTIVE_HAZARD: Official authority bulletin bypass
  [*] --> ACTIVE_HAZARD: M5 PhysicsFloodLoader ground truth load
  ACTIVE_HAZARD --> DECAYING: Natural dissipation H(t) = H_peak * exp(-lambda * dt)
  DECAYING --> SAFETY_HOLD: Phu An tide gauge >= 1.60m or Rain >= 15mm/h
  SAFETY_HOLD --> DECAYING: Water recedes (Safety Hold released)
  DECAYING --> UNLOCKED: Depth drops <= 0.50m (CLOSED flag removed for SUVs)
  UNLOCKED --> DISSIPATED: Depth drops < 0.05m (Tier 1 threshold)
  DISSIPATED --> PURGED: Garbage collection purge_stale(now)
  PURGED --> [*]
""",
}


def draw_styled_box(ax, x, y, w, h, text, title=None, fill="#eef4fa", stroke="#16324f", text_color="#0f172a", radius=0.03):
    box = patches.FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad={radius}", fc=fill, ec=stroke, lw=1.8)
    ax.add_patch(box)
    if title:
        ax.text(x + w / 2, y + h - 0.08, title, ha="center", va="top", fontsize=11, fontweight="bold", color="#16324f")
        ax.text(x + w / 2, y + (h - 0.08) / 2, text, ha="center", va="center", fontsize=9, color=text_color, linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=10, fontweight="bold", color=text_color, linespacing=1.3)


def render_matplotlib_diagrams():
    DIAGRAMS.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    # 1. Write Mermaid sources (.mmd)
    for name, source in SOURCES.items():
        (DIAGRAMS / f"{name}.mmd").write_text(source, encoding="utf-8")

    # Generate AST Package diagram
    modules = {p.stem: p for p in (ROOT / "src/smartroute/hazard_parser").glob("*.py")}
    imports = []
    for name, path in sorted(modules.items()):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module in modules:
                imports.append((name, node.module))
    imports = sorted(set(imports))
    lines = ["flowchart LR"] + [f'  {name}["{name}.py"]' for name in modules]
    lines += [f"  {source} --> {target}" for source, target in imports]
    (DIAGRAMS / "package.mmd").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (EVIDENCE / "module_imports.json").write_text(json.dumps(imports, indent=2) + "\n", encoding="utf-8")

    # Render Diagrams to SVG and PNG using Matplotlib
    # Diagram 1: C4 Context
    fig, ax = plt.subplots(figsize=(14, 8), dpi=300)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("C4 Context: SmartRoute Hazard Ingestion & Dynamic Overlay Subsystem", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    draw_styled_box(ax, 0.5, 5.0, 3.2, 1.8, "Submits raw traffic posts\nvia Facebook, Zalo, social feeds", "Citizen Commuter", "#f8fafc", "#64748b")
    draw_styled_box(ax, 0.5, 2.5, 3.2, 1.8, "Broadcasts severe weather\nand emergency flood warnings", "Traffic Police / Authority", "#f8fafc", "#64748b")
    draw_styled_box(ax, 0.5, 0.2, 3.2, 1.8, "Supplies hydrological mesh\nsnapshots (edge_depths.json)", "M5 Flood Predictor (Dũng)", "#f8fafc", "#64748b")

    draw_styled_box(ax, 5.0, 1.5, 4.0, 5.2, "M4: Few-shot LLM & LUT extraction\nM4: Name-Guided Alley Snapping\nM4: Quorum Consensus Filter (N>=2)\nM6: O(1) Ephemeral Delta Overlay\nM6: Exponential Decay & Safety Hold\nM6: PhysicsFloodLoader Bootstrap", "SmartRoute M4 / M6 Core", "#e7f5ef", "#087f5b")

    draw_styled_box(ax, 10.3, 5.0, 3.2, 1.8, "O(1) concurrent .get(edge, t)\nFIFO Snapshot Isolation", "M8 Routing Engine (Bảo)", "#eff6ff", "#2563eb")
    draw_styled_box(ax, 10.3, 2.6, 3.2, 1.8, "Early warning proximity alerts\non active route edges", "M3 Traffic Alerts (Toàn)", "#eff6ff", "#2563eb")
    draw_styled_box(ax, 10.3, 0.2, 3.2, 1.8, "Google Maps / Grab Commuter\ninteractive routing interface", "M9 Streamlit UI (Long)", "#eff6ff", "#2563eb")

    for y in [5.9, 3.4, 1.1]:
        ax.annotate("", xy=(5.0, y), xytext=(3.7, y), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    for y in [5.9, 3.5, 1.1]:
        ax.annotate("", xy=(10.3, y), xytext=(9.0, y), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "c4_context.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "c4_context.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 2: C4 Container
    fig, ax = plt.subplots(figsize=(14, 8), dpi=300)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("C4 Container: Module M4 and M6 Component Pipeline", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    draw_styled_box(ax, 0.5, 4.8, 3.5, 2.2, "Rule-based regex & few-shot LLM\nIdiomatic depth lookup (LUT)\nSeverity level evaluation", "llm_extractor.py\n(LLMHazardParser)", "#eef4fa", "#16324f")
    draw_styled_box(ax, 4.8, 4.8, 3.8, 2.2, "Bình Thạnh street dictionary\nAccent removal & normalization\nLat/Lon fallback geocoding", "street_resolver.py\n(BinhThanhStreetResolver)", "#eef4fa", "#16324f")
    draw_styled_box(ax, 9.5, 4.8, 4.0, 2.2, "Perpendicular segment projection\nName-guided alley penalty (-25m)\nArterial street bonus (+60m)", "spatial_matcher.py\n(SpatialHazardMatcher)", "#eef4fa", "#16324f")

    draw_styled_box(ax, 0.5, 0.8, 3.5, 2.4, "Spatio-temporal clustering\nQuorum consensus (N >= 2, R <= 50m)\nOfficial bulletin bypass", "consensus_adapter.py\n(ConsensusBridge)", "#eef4fa", "#16324f")
    draw_styled_box(ax, 4.8, 0.8, 4.5, 2.4, "O(1) Ephemeral hash table\nH(t) = H_peak * exp(-lambda * dt)\nPhú An gauge Safety Hold (>= 1.60m)\nTrue memory purge_stale()", "delta_overlay.py\n(InMemoryDeltaOverlay)", "#e7f5ef", "#087f5b")
    draw_styled_box(ax, 10.1, 0.8, 3.4, 2.4, "Reads M5 edge_depths.json\nLoads ground truth flood map\nSolves Cold-Start problem", "delta_overlay.py\n(PhysicsFloodLoader)", "#eef4fa", "#16324f")

    ax.annotate("", xy=(4.8, 5.9), xytext=(4.0, 5.9), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.annotate("", xy=(9.5, 5.9), xytext=(8.6, 5.9), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.annotate("", xy=(2.2, 3.2), xytext=(11.5, 4.8), arrowprops=dict(arrowstyle="->", lw=2, color="#475569", connectionstyle="arc3,rad=-0.2"))
    ax.annotate("", xy=(4.8, 2.0), xytext=(4.0, 2.0), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.annotate("", xy=(9.3, 2.0), xytext=(10.1, 2.0), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "c4_container.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "c4_container.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 3: Use Case Diagram
    fig, ax = plt.subplots(figsize=(13, 8), dpi=300)
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("Use Case Diagram: SmartRoute Hazard Parsing & Overlay System", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    draw_styled_box(ax, 0.5, 5.2, 2.8, 1.6, "Citizen Commuter", None, "#f8fafc", "#475569")
    draw_styled_box(ax, 0.5, 3.2, 2.8, 1.6, "Municipal Authority", None, "#f8fafc", "#475569")
    draw_styled_box(ax, 0.5, 1.2, 2.8, 1.6, "M8 Routing Engine", None, "#f8fafc", "#475569")

    use_cases = [
        (4.5, 6.2, "Submit Unstructured Traffic Report"),
        (4.5, 4.8, "Broadcast Official Municipal Alert"),
        (4.5, 3.4, "Query O(1) Dynamic Edge Hazard State"),
        (4.5, 2.0, "Request FIFO Departure Snapshot Overlay"),
        (4.5, 0.6, "Trigger Environmental Safety Hold / Purge"),
    ]
    for x, y, title in use_cases:
        ellipse = patches.Ellipse((x + 3.2, y + 0.4), 6.4, 0.9, fc="#eef4fa", ec="#2563eb", lw=1.5)
        ax.add_patch(ellipse)
        ax.text(x + 3.2, y + 0.4, title, ha="center", va="center", fontsize=10, fontweight="bold", color="#1e3a8a")

    ax.annotate("", xy=(4.5, 6.6), xytext=(3.3, 6.0), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(4.5, 5.2), xytext=(3.3, 4.0), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(4.5, 3.8), xytext=(3.3, 2.0), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(4.5, 2.4), xytext=(3.3, 2.0), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(4.5, 1.0), xytext=(3.3, 4.0), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "use_case.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "use_case.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 4: Activity Flow
    fig, ax = plt.subplots(figsize=(12, 10), dpi=300)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("Activity Flow: Citizen Report Ingestion to Overlay Injection", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    steps = [
        (4.0, 9.0, 4.0, 0.7, "Start: Raw Vietnamese Post Ingested", "#f8fafc", "#64748b"),
        (4.0, 7.8, 4.0, 0.8, "LLMHazardParser extracts params\n(type, depth LUT, street, severity)", "#eef4fa", "#16324f"),
        (4.0, 6.4, 4.0, 0.8, "StreetResolver fallback if GPS missing\n(Assigns canonical lat/lon)", "#eef4fa", "#16324f"),
        (4.0, 5.0, 4.0, 0.8, "SpatialHazardMatcher finds nearest edge\n(Penalizes alleys -25m, rewards road +60m)", "#eef4fa", "#16324f"),
        (4.0, 3.5, 4.0, 0.9, "ConsensusBridge evaluates quorum\n(N >= 2 within 50m & 5m OR official bypass)", "#fef3c7", "#d97706"),
        (4.0, 1.9, 4.0, 0.9, "InMemoryDeltaOverlay.add_hazard()\n(Sets depth, t_report, decay_lambda, flags)", "#e7f5ef", "#087f5b"),
        (4.0, 0.6, 4.0, 0.7, "End: Live O(1) Lookup Ready for Router", "#f8fafc", "#64748b"),
    ]
    for x, y, w, h, text, fill, stroke in steps:
        draw_styled_box(ax, x, y, w, h, text, None, fill, stroke)

    for y in [9.0, 7.8, 6.4, 5.0, 3.5, 1.9]:
        ax.annotate("", xy=(6.0, y - 0.5), xytext=(6.0, y), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "activity_hazard_ingestion.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "activity_hazard_ingestion.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 5: Sequence Diagram
    fig, ax = plt.subplots(figsize=(14, 8), dpi=300)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("Sequence: End-to-End Hazard Extraction, Snapping, and Overlay Retrieval", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    cols = [(1.5, "Citizen / Sensor"), (4.5, "LLMHazardParser"), (7.5, "SpatialMatcher"), (10.5, "DeltaOverlay"), (13.0, "M8 Router")]
    for x, name in cols:
        draw_styled_box(ax, x - 1.1, 7.0, 2.2, 0.7, name, None, "#f1f5f9", "#475569")
        ax.plot([x, x], [0.8, 7.0], color="#94a3b8", ls="--", lw=1.5)

    seq = [
        (1.5, 4.5, 6.2, "1. Raw post: 'Nguyễn Hữu Cảnh ngập 50cm'"),
        (4.5, 7.5, 5.4, "2. snap_report(lat, lon, street_name)"),
        (7.5, 4.5, 4.6, "3. Return EdgeMatch((1001, 1002, 0), conf=0.95)"),
        (4.5, 10.5, 3.8, "4. Ingest & verify consensus -> add_hazard()"),
        (13.0, 10.5, 2.8, "5. plan_route: query overlay.get(edge, t)"),
        (10.5, 13.0, 1.8, "6. Return HazardState(depth_m=0.48, flags={'CLOSED'})"),
    ]
    for x1, x2, y, label in seq:
        ax.annotate("", xy=(x2, y), xytext=(x1, y), arrowprops=dict(arrowstyle="->", lw=1.8, color="#1e3a8a"))
        mid = (x1 + x2) / 2
        ax.text(mid, y + 0.15, label, ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#1e293b")

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "sequence_overlay_update.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "sequence_overlay_update.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 6: State Lifecycle
    fig, ax = plt.subplots(figsize=(14, 8), dpi=300)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("State Machine: Hazard Lifecycle, Exponential Decay & Safety Hold", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    states = [
        (1.0, 5.0, 3.0, 1.8, "Single report submitted\\nWaiting for N >= 2 quorum", "PENDING_CONSENSUS", "#fef3c7", "#d97706"),
        (5.5, 5.0, 3.0, 1.8, "Quorum verified or official alert\\nRegistered in delta hash table", "ACTIVE_HAZARD", "#fee2e2", "#ef4444"),
        (10.0, 5.0, 3.0, 1.8, "Phú An river stage >= 1.60m\\nDecay frozen (lambda = 0)", "SAFETY_HOLD", "#fee2e2", "#b91c1c"),
        (5.5, 1.2, 3.0, 1.8, "H(t) = H_peak * exp(-lambda*dt)\\nWater gradually recedes", "EXPONENTIAL_DECAY", "#eff6ff", "#2563eb"),
        (1.0, 1.2, 3.0, 1.8, "Water drops < 0.05m or > TTL\\nPurged via purge_stale()", "DISSIPATED / PURGED", "#f1f5f9", "#64748b"),
    ]
    for x, y, w, h, text, title, fill, stroke in states:
        draw_styled_box(ax, x, y, w, h, text, title, fill, stroke)

    ax.annotate("", xy=(5.5, 5.9), xytext=(4.0, 5.9), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.text(4.75, 6.1, "Quorum N>=2", ha="center", fontsize=8.5, color="#475569")

    ax.annotate("", xy=(10.0, 6.3), xytext=(8.5, 6.3), arrowprops=dict(arrowstyle="->", lw=2, color="#b91c1c"))
    ax.text(9.25, 6.5, "Tide >= 1.60m", ha="center", fontsize=8.5, color="#b91c1c")

    ax.annotate("", xy=(8.5, 5.5), xytext=(10.0, 5.5), arrowprops=dict(arrowstyle="->", lw=2, color="#2563eb"))
    ax.text(9.25, 5.2, "Tide < 1.60m", ha="center", fontsize=8.5, color="#2563eb")

    ax.annotate("", xy=(7.0, 3.0), xytext=(7.0, 5.0), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.text(7.1, 4.0, "Time elapsed", ha="left", fontsize=8.5, color="#475569")

    ax.annotate("", xy=(4.0, 2.1), xytext=(5.5, 2.1), arrowprops=dict(arrowstyle="->", lw=2, color="#475569"))
    ax.text(4.75, 2.3, "Depth < 0.05m", ha="center", fontsize=8.5, color="#475569")

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "state_hazard_lifecycle.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "state_hazard_lifecycle.svg", bbox_inches="tight")
    plt.close(fig)

    # Diagram 7: Package Diagram
    fig, ax = plt.subplots(figsize=(14, 8), dpi=300)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    ax.set_title("Package Diagram: Module Dependencies in smartroute.hazard_parser", fontsize=14, fontweight="bold", pad=20, color="#0f172a")

    pkg_boxes = [
        (1.0, 5.5, 2.8, 1.8, "Domain Dataclasses\nParsedHazardReport\nHazardState, GeoPoint", "models.py", "#eef4fa", "#16324f"),
        (5.5, 5.5, 3.0, 1.8, "Geocoding Dictionary\nBinhThanhStreetResolver\nremove_accents()", "street_resolver.py", "#eef4fa", "#16324f"),
        (10.0, 5.5, 3.0, 1.8, "Spatial Snapping\nSpatialHazardMatcher\nAlley Disambiguation", "spatial_matcher.py", "#eef4fa", "#16324f"),
        (1.0, 1.5, 3.0, 2.0, "NLP Parsing\nLLMHazardParser\nIdiomatic LUT", "llm_extractor.py", "#eef4fa", "#16324f"),
        (5.5, 1.5, 3.0, 2.0, "Consensus Clustering\nConsensusBridge\nMockDuyFilter", "consensus_adapter.py", "#eef4fa", "#16324f"),
        (10.0, 1.5, 3.0, 2.0, "In-Memory Overlay\nInMemoryDeltaOverlay\nPhysicsFloodLoader", "delta_overlay.py", "#e7f5ef", "#087f5b"),
    ]
    for x, y, w, h, text, title, fill, stroke in pkg_boxes:
        draw_styled_box(ax, x, y, w, h, text, title, fill, stroke)

    ax.annotate("", xy=(3.8, 6.4), xytext=(5.5, 6.4), arrowprops=dict(arrowstyle="<-", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(8.5, 6.4), xytext=(10.0, 6.4), arrowprops=dict(arrowstyle="<-", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(2.5, 5.5), xytext=(2.5, 3.5), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(7.0, 5.5), xytext=(2.5, 3.5), arrowprops=dict(arrowstyle="->", lw=1.5, color="#64748b", connectionstyle="arc3,rad=-0.1"))
    ax.annotate("", xy=(4.0, 2.5), xytext=(5.5, 2.5), arrowprops=dict(arrowstyle="<-", lw=1.5, color="#64748b"))
    ax.annotate("", xy=(8.5, 2.5), xytext=(10.0, 2.5), arrowprops=dict(arrowstyle="<-", lw=1.5, color="#64748b"))

    fig.tight_layout()
    fig.savefig(DIAGRAMS / "package.png", bbox_inches="tight")
    fig.savefig(DIAGRAMS / "package.svg", bbox_inches="tight")
    plt.close(fig)

    print("Successfully generated all 7 Mermaid sources, SVG, and PNG diagrams.")


if __name__ == "__main__":
    render_matplotlib_diagrams()
