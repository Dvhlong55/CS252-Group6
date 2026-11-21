"""Exercise Week 8 routing over HTTP; use direct handlers if binding is denied."""

from __future__ import annotations

import importlib.util
import itertools
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import urlopen

from smartroute.routing.fallback import FallbackResult, is_continuous, max_gap_m
from smartroute.routing.types import RouteResult, RouteStatus

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/routing/week8/server_smoke.json"
ORIGINS = ("hang_xanh", "ba_chieu", "bx_mien_dong", "binh_trieu")
DESTINATIONS = ("ftu2", "hutech", "landmark81", "ung_van_khiem", "thanh_da")


def load_server():
    spec = importlib.util.spec_from_file_location("week8_server", ROOT / "server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def direct_call(module, query):
    captured = []
    handler = SimpleNamespace(send_json_response=captured.append)
    module.SmartRouteHandler.handle_route_api(handler, query)
    # Match browsers: Infinity/NaN are not valid JSON.
    return json.loads(json.dumps(captured[0], allow_nan=False))


def matrix(call, mode):
    records = []
    for origin, destination, tier, clock in itertools.product(
        ORIGINS, DESTINATIONS, ("SCOOTER_AUTO", "SUV"), ("17:30", "10:00")
    ):
        query = urlencode(dict(orig=origin, dest=destination, veh=tier, time=clock))
        started = time.perf_counter()
        result = call(query)
        elapsed = (time.perf_counter() - started) * 1000
        expected = "astar_offline" if mode == "normal" else "osrm_precomputed"
        assert result["engine"] == expected, (query, result)
        assert is_continuous(result["coords"]), query
        assert len(result["coords"]) > 2, query
        if tier == "SCOOTER_AUTO" and clock == "17:30":
            assert result["crosses_flood_zone"] is False, query
        assert result["latency_ms"] >= 0
        records.append(
            {
                "query": query,
                "response_ms": round(elapsed, 3),
                "coordinate_count": len(result["coords"]),
                "max_gap_m": round(max_gap_m(result["coords"]), 3),
                **{
                    k: result.get(k)
                    for k in (
                        "engine",
                        "status",
                        "latency_ms",
                        "crosses_flood_zone",
                        "is_rerouted",
                        "max_depth_m",
                        "flood_zone_avoided",
                    )
                },
            }
        )
    return records


def http_mode(mode):
    environment = dict(os.environ, PYTHONUNBUFFERED="1")
    environment.pop("SMARTROUTE_FORCE_FALLBACK", None)
    if mode == "fallback":
        environment["SMARTROUTE_FORCE_FALLBACK"] = "1"
    started = time.perf_counter()
    with tempfile.TemporaryFile(mode="w+t") as log:
        process = subprocess.Popen(
            [sys.executable, "-u", "server.py", "5599"],
            cwd=ROOT,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            while time.perf_counter() - started < 90:
                log.seek(0)
                content = log.read()
                if "SmartRoute Live Web Visualizer is Running!" in content:
                    break
                if process.poll() is not None:
                    if (
                        "PermissionError" in content
                        or "Operation not permitted" in content
                    ):
                        return {"transport": "direct_handler", "bind_error": content}
                    raise RuntimeError(content)
                time.sleep(0.1)
            else:
                raise TimeoutError("Server did not become ready: " + content)
            ready_s = time.perf_counter() - started
            if mode == "normal":
                assert "A* warm-up done" in content, content

            def request(query):
                with urlopen(
                    f"http://127.0.0.1:5599/api/route?{query}", timeout=10
                ) as response:
                    return json.loads(
                        response.read(),
                        parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)),
                    )

            records = matrix(request, mode)
            return {
                "transport": "http",
                "ready_s": round(ready_s, 3),
                "startup_log": content,
                "records": records,
            }
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            assert process.poll() is not None
            print(f"{mode}: server stopped", flush=True)


def fault_probes(module):
    query = "orig=hang_xanh&dest=ftu2&veh=SCOOTER_AUTO&time=17:30"
    outcomes = {}
    with (
        patch.object(module, "ROUTER_AVAILABLE", True),
        patch.object(module, "GRAPH", module.GRAPH or object()),
        patch.object(module, "basin_edges", return_value={b["id"]: [] for b in module.HYDROLOGY_BASINS[1:]}),
    ):
        with (
            patch.object(
                module,
                "plan_route",
                return_value=RouteResult(
                    RouteStatus.NO_SAFE_ROUTE,
                    total_time_s=float("inf"),
                    explanation=["all roads flooded"],
                ),
            ),
            patch.object(
                module, "fallback_route", side_effect=AssertionError("Unsafe fallback")
            ),
        ):
            result = direct_call(module, query)
            assert result["status"] == "NO_SAFE_ROUTE" and result["coords"] == []
            assert result["total_time_s"] is None and result["is_rerouted"] is False
            outcomes["honest_no_safe_route_preserved_strict_json"] = True
        failures = {
            "invalid_node": RouteResult(RouteStatus.INVALID_INPUT),
            "missing_graph": RouteResult(
                RouteStatus.NO_SAFE_ROUTE,
                explanation=["Offline graph unavailable: missing"],
            ),
            "broken_polyline": RouteResult(
                RouteStatus.OK, coords=[(10.8, 106.7), (10.83, 106.74)]
            ),
            "exception": RuntimeError("dead graph"),
        }
        for name, failure in failures.items():
            mock_args = (
                {"side_effect": failure}
                if isinstance(failure, Exception)
                else {"return_value": failure}
            )
            with patch.object(module, "plan_route", **mock_args):
                result = direct_call(module, query)
                assert result["engine"] == "osrm_precomputed"
                outcomes[name] = result["engine"]
    with patch.object(module, "ROUTER_AVAILABLE", False):
        with patch.object(
            module, "fallback_route", return_value=FallbackResult("unavailable", None)
        ):
            result = direct_call(module, query)
            assert result["status"] == "ROUTING_UNAVAILABLE" and result["coords"] == []
            outcomes["all_engines_down"] = result["status"]
        for avoided in (False, True):
            coords = (
                [[10.8016, 106.7115], [10.8018, 106.7120]]
                if avoided
                else [[10.8059, 106.7160], [10.8060, 106.7161]]
            )
            route = {
                "coords": coords,
                "distance_m": 10.0,
                "total_time_s": 1.0,
                "flood_zone_avoided": avoided,
            }
            with patch.object(
                module,
                "fallback_route",
                return_value=FallbackResult("osrm_live", route),
            ):
                result = direct_call(module, query)
                if not avoided:
                    assert result["status"] == "ROUTING_UNAVAILABLE" and result["coords"] == []
                    outcomes["live_blocked_geometry_rejected"] = True
                    continue
                assert (
                    result["status"] == "DEGRADED_DATA" and result["alert"]["triggered"]
                )
                assert result["flood_zone_avoided"] is avoided
                if not avoided:
                    assert not result["is_rerouted"]
                outcomes[f"live_avoided_{avoided}"] = result["status"]
    return outcomes


def main():
    results = {}
    module = None
    for mode in ("normal", "fallback"):
        result = http_mode(mode)
        if result["transport"] == "direct_handler":
            module = module or load_server()
            with patch.object(module, "ROUTER_AVAILABLE", mode == "normal"):
                result["records"] = matrix(lambda q: direct_call(module, q), mode)
        result["servers_stopped"] = True
        results[mode] = result
        print(f"{mode}: {len(result['records'])} routes PASS", flush=True)
    module = module or load_server()
    results["fault_probes"] = fault_probes(module)
    results["command"] = f"{sys.executable} scripts/week8_server_smoke.py"
    results["pass"] = True
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                mode: {
                    "calls": len(results[mode]["records"]),
                    "transport": results[mode]["transport"],
                    "max_response_ms": max(
                        r["response_ms"] for r in results[mode]["records"]
                    ),
                }
                for mode in ("normal", "fallback")
            },
            indent=2,
        )
    )
    print(f"Fault probes PASS; evidence: {OUTPUT}")


if __name__ == "__main__":
    main()
