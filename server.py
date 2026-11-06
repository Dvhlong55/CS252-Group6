"""SmartRoute Integrated Live Server
Serves static frontend + Live backend pipeline connecting:
- M2 Graph & M8 Router (Nguyen Thai Bao)
- M5 Flood Estimation (Pham Tien Dung)
- M6 Delta Overlay (Le Quang Nguyen Phuc)
- M3 Webster Signals & Proximity Alerts (Tran Duc Toan)
- M9 UX/UI (Do Viet Hoang Long)
"""

from __future__ import annotations

import json
import math
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Setup Python paths
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing.api import default_graph, plan_route, Vehicle
from smartroute.signals.webster import signal_delay
from smartroute.alerts.proximity import check_route_proximity_alerts
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from flood_predictor.water_depth import calculate_h_water

# Pre-load graph in memory once
print("Loading OSMnx graph for Binh Thanh...")
GRAPH = default_graph()
print(f"OSMnx Graph loaded: {GRAPH.number_of_nodes()} nodes, {GRAPH.number_of_edges()} edges")

LANDMARKS = {
    "hang_xanh": (10.8016, 106.7115),
    "ba_chieu": (10.8005, 106.6974),
    "hutech": (10.8021, 106.7145),
    "ftu2": (10.8048, 106.7176),
    "landmark81": (10.7950, 106.7218),
    "ung_van_khiem": (10.8080, 106.7180),
    "bx_mien_dong": (10.8143, 106.7117),
    "binh_trieu": (10.8183, 106.7134),
    "thanh_da": (10.8297, 106.7360),
}

FLOOD_EDGE = (366419346, 12437015526, 0)


class SmartRouteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT.parent), **kwargs)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/route":
            self.handle_route_api(url.query)
        else:
            super().do_GET()

    def handle_route_api(self, query_string: str):
        params = parse_qs(query_string)
        orig_key = params.get("orig", ["hang_xanh"])[0]
        dest_key = params.get("dest", ["ftu2"])[0]
        veh_str = params.get("veh", ["SCOOTER_AUTO"])[0]
        scen = params.get("scen", ["flood"])[0]

        # 1. Resolve coordinates
        orig_coord = LANDMARKS.get(orig_key, (10.8016, 106.7115))
        dest_coord = LANDMARKS.get(dest_key, (10.8048, 106.7176))

        # 2. Resolve Vehicle
        try:
            vehicle = Vehicle(veh_str)
        except ValueError:
            vehicle = Vehicle.SCOOTER_AUTO

        # 3. Simulate Dung's M5 flood depth calculation
        t_now = time.time()
        overlay = None
        flood_depth = 0.0

        if scen == "flood":
            h_calc = calculate_h_water(
                road_elevation_m=1.2,
                tide_level_m=1.52,
                rainfall_mm=25.0
            )
            flood_depth = round(h_calc.h_water_m, 2)  # ~0.32 - 0.35m

            # 4. Populate Phuc's M6 Delta Overlay
            overlay = InMemoryDeltaOverlay()
            overlay.add_hazard(
                edge=FLOOD_EDGE,
                hazard_type="FLOOD",
                depth_m=flood_depth,
                severity="HIGH",
                t_report=t_now
            )

        # 5. Execute Bao's M8 Router (OSMnx + A*)
        res = plan_route(
            origin=orig_coord,
            destination=dest_coord,
            depart_at=t_now,
            vehicle=vehicle,
            overlay=overlay,
            graph=GRAPH,
            k_alternatives=0
        )

        # 6. Check Toan's M3 Proximity Alerts
        alert_info = {"triggered": False, "message": ""}
        if overlay is not None and res.edges:
            try:
                alert = check_route_proximity_alerts(
                    current_coord=orig_coord,
                    upcoming_edges=res.edges,
                    overlay=overlay,
                    vehicle=vehicle,
                    current_time=t_now
                )
                alert_info = {
                    "triggered": alert.triggered,
                    "level": alert.level.value if alert.level else None,
                    "message": alert.message_vi if alert.message_vi else "",
                    "reroute": alert.reroute_suggested
                }
            except Exception:
                pass

        # 7. Formulate consumer-friendly response
        is_blocked = (scen == "flood" and vehicle.h_safe < flood_depth)
        
        response_data = {
            "status": res.status.value,
            "distance_m": round(res.distance_m, 1),
            "total_time_s": round(res.total_time_s, 1),
            "eta_minutes": max(1, int(round(res.total_time_s / 60))) if math.isfinite(res.total_time_s) else None,
            "coords": res.coords,
            "max_depth_m": res.max_depth_m,
            "margin_m": res.min_clearance_margin_m,
            "is_rerouted": is_blocked,
            "flood_depth_cm": int(flood_depth * 100),
            "vehicle_safe_cm": int(vehicle.h_safe * 100),
            "alert": alert_info,
            "explanation": res.explanation
        }

        # Send JSON response
        encoded = json.dumps(response_data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(encoded)


def run_server(port=5500):
    server_address = ("127.0.0.1", port)
    httpd = ThreadingHTTPServer(server_address, SmartRouteHandler)
    print(f"SmartRoute Live Server running at http://localhost:{port}/")
    httpd.serve_forever()


if __name__ == "__main__":
    run_server()
