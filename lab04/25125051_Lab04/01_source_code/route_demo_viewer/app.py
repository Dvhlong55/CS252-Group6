"""Streamlit entry point for the separate, read-only Lab04 demonstration."""

import json
from datetime import datetime
from time import perf_counter
from zoneinfo import ZoneInfo

import streamlit as st
from render import ACCEPTED, PRESETS, build_map, format_metrics, make_overlay
from streamlit_folium import st_folium

from smartroute.routing.api import default_graph, plan_route
from smartroute.routing.types import Vehicle

st.set_page_config(page_title="SmartRoute · Lab04", page_icon="↗", layout="wide")
st.markdown(
    """
<style>
.block-container {padding-top:1.5rem; padding-bottom:1rem;}
h1 {font-size:2rem !important; letter-spacing:-0.04em;}
[data-testid="stMetricValue"] {font-size:1.65rem;}
[data-testid="stSidebar"] {background:#f3f6f8;}
[data-testid="stToolbar"] {visibility:hidden;}
</style>
""",
    unsafe_allow_html=True,
)

SCENARIOS = {
    "normal": ("none", "Scooter", False),
    "flood_scooter": ("flood", "Scooter", False),
    "flood_suv": ("flood", "SUV", False),
    "closure": ("closure", "Scooter", False),
    "compare": ("none", "Scooter", True),
}
VEHICLES = {
    "Scooter": Vehicle.SCOOTER_AUTO,
    "Sedan": Vehicle.SEDAN,
    "Manual motorbike": Vehicle.MOTORBIKE_MANUAL,
    "SUV": Vehicle.SUV,
}
OVERLAYS = {"None": "none", "Bạch Đằng flood": "flood", "Bạch Đằng closure": "closure"}
scenario = st.query_params.get("scenario", "normal")
initial_kind, initial_vehicle, initial_compare = SCENARIOS.get(
    scenario, SCENARIOS["normal"]
)


@st.cache_resource
def cached_graph():
    return default_graph()


with st.sidebar:
    st.subheader("Route inputs")
    mode = st.radio("Locations", ["Presets", "Manual coordinates"], horizontal=True)
    if mode == "Presets":
        origin_name = st.selectbox("Origin", list(PRESETS), index=0)
        destination_name = st.selectbox("Destination", list(PRESETS), index=1)
        origin, destination = PRESETS[origin_name], PRESETS[destination_name]
    else:
        origin_text = st.text_input(
            "Origin latitude, longitude", "10.8028292,106.7113467"
        )
        destination_text = st.text_input(
            "Destination latitude, longitude", "10.8012855,106.7129055"
        )
        try:
            origin = tuple(map(float, origin_text.split(",")))
            destination = tuple(map(float, destination_text.split(",")))
        except ValueError:
            st.error(
                "Enter latitude and longitude as two numbers separated by a comma."
            )
            st.stop()
    vehicle_label = st.selectbox(
        "Vehicle", list(VEHICLES), index=list(VEHICLES).index(initial_vehicle)
    )
    model = st.selectbox("Cost model", ["V3", "V2", "V1"])
    algorithm = st.selectbox(
        "Algorithm",
        ["astar", "dijkstra"],
        format_func=lambda name: "A*" if name == "astar" else "Dijkstra",
    )
    hazard_label = st.selectbox(
        "Simulated overlay",
        list(OVERLAYS),
        index=list(OVERLAYS.values()).index(initial_kind),
    )
    depth = st.slider(
        "Flood depth (m)",
        0.0,
        0.6,
        0.3,
        0.01,
        disabled=OVERLAYS[hazard_label] == "none",
    )
    departure_text = st.text_input("Departure · ICT (UTC+7)", "2026-11-06 17:30")
    compare = st.checkbox("Compare Dijkstra and A*", value=initial_compare)

st.title("SmartRoute · Route Demo Viewer")
st.caption(
    "Nguyễn Thái Bảo · 25125051 · M2 Graph Architecture + M8 Routing Engine · Separate Lab04 demo"
)
st.caption(
    "Simulation · cached Bình Thạnh OSM roads · synthetic hazards and reference travel-time assumptions"
)
try:
    departure = (
        datetime.strptime(departure_text, "%Y-%m-%d %H:%M")
        .replace(tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        .timestamp()
    )
except ValueError:
    st.error("Enter departure as YYYY-MM-DD HH:MM in ICT.")
    st.stop()

try:
    graph = cached_graph()
except (OSError, ValueError) as error:
    st.error(f"Offline graph setup failed. {error}")
    st.stop()

vehicle = VEHICLES[vehicle_label]
kind = OVERLAYS[hazard_label]
overlay = make_overlay(kind, depth, departure)
started = perf_counter()
result = plan_route(
    origin,
    destination,
    departure,
    vehicle,
    cost_model=model,
    algorithm=algorithm,
    overlay=overlay,
    k_alternatives=2,
    graph=graph,
)
route_map = build_map(graph, result, vehicle, overlay, departure)
render_seconds = perf_counter() - started
metrics = format_metrics(result, vehicle)
hazard_summary = f"{hazard_label} · {depth:.2f} m" if kind == "flood" else hazard_label
summary = (
    f"{vehicle_label} · {model} · {algorithm} · {hazard_summary} · {departure_text} ICT"
)
if result.status in ACCEPTED:
    st.success(f"{result.status.value} · Independent verifier accepted · {summary}")
else:
    st.error(f"{result.status.value} · {summary}")
    st.write(" ".join(result.explanation))
columns = st.columns(5)
for column, name in zip(
    columns, ["ETA", "Distance", "Edges", "Max depth / H_safe", "Runtime"]
):
    column.metric(name, metrics[name])
st.caption(
    f"Expanded nodes {result.nodes_expanded} · Warm route + map {render_seconds:.3f} s · Origin {origin} → Destination {destination}"
)
comparison = []
if compare:
    for method in ["dijkstra", "astar"]:
        candidate = plan_route(
            origin,
            destination,
            departure,
            vehicle,
            cost_model=model,
            algorithm=method,
            overlay=overlay,
            k_alternatives=2,
            graph=graph,
        )
        comparison.append(
            {
                "Algorithm": method,
                "Status": candidate.status.value,
                "Objective": candidate.objective_cost,
                "Unit": candidate.objective_unit,
                "ETA (s)": candidate.total_time_s,
                "Runtime (ms)": candidate.latency_ms,
                "Expanded nodes": candidate.nodes_expanded,
            }
        )
    st.dataframe(comparison, hide_index=True, width="stretch")
st_folium(
    route_map,
    height=370 if compare else 430,
    use_container_width=True,
    returned_objects=[],
)
st.caption(
    "Green · verified route     Grey · alternatives     Red · hazard     Dashed red · impassable hazard"
)
if result.alternatives:
    st.write(
        "  ·  ".join(
            f"Alternative {i} — {a.total_time_s:.2f} s, {a.distance_m:.1f} m"
            for i, a in enumerate(result.alternatives, 1)
        )
    )
with st.expander("Route evidence and API explanation"):
    st.write(result.explanation)
    st.code(
        json.dumps(
            {
                "scenario": scenario,
                "simulation": True,
                "input": {
                    "origin": origin,
                    "destination": destination,
                    "vehicle": vehicle.value,
                    "model": model,
                    "algorithm": algorithm,
                    "overlay": kind,
                    "depth_m": depth,
                    "depart_at": departure,
                },
                "result": result.to_dict(include_telemetry=True),
                "comparison": comparison,
                "warm_render_s": render_seconds,
            },
            ensure_ascii=False,
        ),
        language="json",
    )
st.caption(
    "© OpenStreetMap contributors · ODbL · Hoàng Long owns the team's integrated Streamlit UI."
)
