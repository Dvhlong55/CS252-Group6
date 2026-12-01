"""Isolated, offline wall-clock/RSS worker; coverage instrumentation is not timing."""

import json
import platform
import random
import socket
import sys
from time import perf_counter

import numpy as np

from smartroute.routing import Vehicle, plan_route
from smartroute.routing.graph_builder import load_graph


def blocked(*args, **kwargs):
    raise RuntimeError("Network disabled in performance worker")


socket.create_connection = socket.getaddrinfo = blocked
socket.socket.connect = socket.socket.connect_ex = socket.socket.sendto = blocked
start = perf_counter()
graph = load_graph()
load_s = perf_counter() - start
rng = random.Random(42)
nodes = sorted(graph)
latencies = []
expanded = []
for _ in range(200):
    source, target = rng.sample(nodes, 2)
    start = perf_counter()
    result = plan_route(
        source,
        target,
        1794479400.0,
        Vehicle.SCOOTER_AUTO,
        graph=graph,
        cost_model="V3-TD",
        k_alternatives=0,
    )
    assert result.status.value == "OK", result.to_dict()
    latencies.append((perf_counter() - start) * 1000)
    expanded.append(result.nodes_expanded)
try:
    import resource
    peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1024**2 if sys.platform == "darwin" else 1024
    )
except ImportError:
    import ctypes
    from ctypes import wintypes

    class _PMC(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    pmc = _PMC(cb=ctypes.sizeof(_PMC))
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    h = kernel32.GetCurrentProcess()
    peak_rss_mb = (
        pmc.PeakWorkingSetSize / (1024**2)
        if psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
        else 0.0
    )
print(
    json.dumps(
        dict(
            pairs=200,
            seed=42,
            model="V3-TD[reference,FIFO-upper-envelope]",
            algorithm="astar",
            alternatives=0,
            snapping=False,
            load_s=load_s,
            p50_ms=float(np.percentile(latencies, 50)),
            p95_ms=float(np.percentile(latencies, 95)),
            peak_rss_mb=peak_rss_mb,
            mean_expanded=float(np.mean(expanded)),
            platform=platform.platform(),
            python=platform.python_version(),
            latency_ms=latencies,
        )
    )
)
