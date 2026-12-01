"""Synthetic 300,000-edge HCMC city-wide M5 vectorized B1 scale benchmark.

Run:
    .venv/Scripts/python.exe tests/benchmark/benchmark_hcmc_scale.py
"""

from __future__ import annotations

import math
import sys
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from flood_predictor.area_config import load_area_config, resolve_area_forecast_locations
from flood_predictor.forecast import compute_idw_weights
from flood_predictor.future_forecast import _CompiledEdgeStore, _ForcingPoint
from flood_predictor.tide_network import MultiStationTideBank
from flood_predictor.water_depth import _compile_drainage_params


def run_benchmark(n_edges: int = 300_000, n_subset: int = 18_000) -> dict[str, float]:
    cfg = load_area_config(REPO_ROOT / "configs/areas/hcmc_m2.json")
    locs = resolve_area_forecast_locations(cfg)
    rain_coords = [(lat, lon) for _, lat, lon in locs]
    as_of = datetime(2026, 11, 21, 9, 0, tzinfo=timezone.utc)
    valid_at = datetime(2026, 11, 21, 10, 30, tzinfo=timezone.utc)

    bank = MultiStationTideBank.from_config(cfg, as_of=as_of)
    assert bank is not None

    rng = np.random.default_rng(42)
    tracemalloc.start()

    # Synthesize 300,000 compiled HCMC road edge vectors directly in _CompiledEdgeStore
    t0 = time.perf_counter()
    store = _CompiledEdgeStore.__new__(_CompiledEdgeStore)
    store.config = cfg
    store.elevation_mode = "provided"
    store.allow_assumed = True
    store.drainage_model = cfg["drainage_model"]
    store.compiled_drainage = _compile_drainage_params(cfg["drainage_model"])
    store._full_area_loaded = True
    store._vec_ready = True
    store._vec_cache_datums = bank.all_datums
    store._vec_edge_ids = tuple(f"e{i}" for i in range(n_edges))
    store._vec_edge_tuples = (None,) * n_edges
    store._vec_valid_edge_idx = np.arange(n_edges, dtype=np.int64)
    store._vec_elev = rng.uniform(0.9, 6.5, size=n_edges).astype(np.float64)
    store._vec_offset = np.full(n_edges, 0.89, dtype=np.float64)
    store._vec_drain = rng.uniform(22.0, 30.0, size=n_edges).astype(np.float64)
    store._vec_runoff = np.full(n_edges, 5.0, dtype=np.float64)
    store._vec_basin = (store._vec_elev < 3.5)
    store._vec_mid_lat = rng.uniform(10.45, 11.10, size=n_edges).astype(np.float64)
    store._vec_mid_lon = rng.uniform(106.45, 106.95, size=n_edges).astype(np.float64)
    store._vec_tide_transfer_ids = tuple(None for _ in range(n_edges))
    store._vec_multi_piece_edges = []
    store._vec_rain_weights = None
    store._vec_rain_weights_key = None
    store._vec_tide_station_idx = None
    store._vec_tide_station_key = None
    build_ms = (time.perf_counter() - t0) * 1000.0

    # Pre-build IDW weight matrix (300k x 7 float32) and nearest tide station index (300k int16)
    t_idw = time.perf_counter()
    weights = store._get_rain_weights(rain_coords)
    idw_ms = (time.perf_counter() - t_idw) * 1000.0

    t_sta = time.perf_counter()
    station_idx = store._get_tide_station_indices(bank)
    station_ms = (time.perf_counter() - t_sta) * 1000.0

    # Build 12-step (3h @ 15-min) B1 warmup matrix for 7 rain points + 3 tide stations
    step_times = [valid_at - timedelta(minutes=15 * (11 - k)) for k in range(12)]
    tide_mat = bank.predict_matrix(step_times, as_of=as_of)
    rain_mat = rng.uniform(2.0, 18.0, size=(12, len(rain_coords))).astype(np.float64)
    b1_grid_steps = (rain_mat, list(tide_mat))

    forcing = _ForcingPoint(
        valid_at=valid_at,
        lead_hours=1.5,
        within_horizon=True,
        rainfall_mm=float(np.mean(rain_mat[-4:].sum(axis=0))),
        rain_method="observed_sum",
        tide_level_m=tide_mat[-1][0],
        tide_method="harmonic",
        tide_age_hours=0.0,
        tide_datums=bank.all_datums,
        tide_reason=None,
        stale=False,
        rainfall_by_point=tuple(float(v) for v in rain_mat[-4:].sum(axis=0)),
        tide_by_station=tide_mat[-1],
    )

    # Full-city B1 evaluation (300,000 edges, 12 warmup steps, 7 rain points, 3 tide stations)
    t_full = time.perf_counter()
    depths_full, valid_full = store.evaluate_all_depths_vectorized(
        forcing,
        1.0,
        hydrology_mode="b1_stateful",
        b1_grid_steps=b1_grid_steps,
        b1_step_hours=0.25,
        b1_recession_scale=1.0,
        rain_point_coords=rain_coords,
        tide_bank=bank,
    )
    full_b1_ms = (time.perf_counter() - t_full) * 1000.0

    # 5 km radius flood-map subset evaluation (~18,000 edges)
    subset_indices = np.arange(0, n_subset, dtype=np.int64)
    t_sub = time.perf_counter()
    depths_sub, valid_sub = store.evaluate_all_depths_vectorized(
        forcing,
        1.0,
        hydrology_mode="b1_stateful",
        b1_grid_steps=b1_grid_steps,
        b1_step_hours=0.25,
        b1_recession_scale=1.0,
        subset_indices=subset_indices,
        rain_point_coords=rain_coords,
        tide_bank=bank,
    )
    subset_b1_ms = (time.perf_counter() - t_sub) * 1000.0

    # Verify numerical parity between subset and full evaluation
    np.testing.assert_allclose(depths_sub[:n_subset], depths_full[:n_subset], rtol=1e-7, atol=1e-7)
    assert int(valid_full.sum()) == n_edges
    assert int(valid_sub.sum()) == n_subset

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    results = {
        "n_edges": float(n_edges),
        "n_subset": float(n_subset),
        "n_rain_points": float(len(rain_coords)),
        "n_tide_stations": float(len(bank.station_ids)),
        "idw_matrix_mb": weights.nbytes / (1024 * 1024),
        "station_idx_mb": station_idx.nbytes / (1024 * 1024),
        "build_ms": build_ms,
        "idw_precompute_ms": idw_ms,
        "station_precompute_ms": station_ms,
        "full_city_b1_ms": full_b1_ms,
        "subset_5km_b1_ms": subset_b1_ms,
        "speedup_ratio": full_b1_ms / max(0.01, subset_b1_ms),
        "wet_edges_full": float(np.sum(depths_full >= 0.01)),
        "peak_traced_mb": peak_bytes / (1024 * 1024),
    }
    return results


if __name__ == "__main__":
    res = run_benchmark()
    print("=== HCMC City-Wide M5 Scale Benchmark (300,000 edges / 7 rain pts / 3 tide stations) ===")
    for k, v in res.items():
        if isinstance(v, float) and math.isfinite(v):
            print(f"  {k:24s}: {v:,.2f}")
