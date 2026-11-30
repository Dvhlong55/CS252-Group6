"""Unit & integration tests for HCMC city-wide M5 flood predictor scaling."""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from flood_predictor import (
    CitywideFloodForecaster,
    FABDEMSampler,
    FutureFloodForecaster,
    MultiStationTideBank,
    capture_rain_grid,
    compute_idw_weights,
    resolve_area_forecast_locations,
    select_rain_grid,
)
from flood_predictor.area_config import load_area_config, validate_area_config
from flood_predictor.demo_hydrology import CITYWIDE_HYDROLOGY_BASINS, compute_hydrology_snapshot
from flood_predictor.open_meteo import multi_location_forecast_url, normalize_multi
from flood_predictor.road_provider import M2RoadProvider
from flood_predictor.zoning import (
    build_area_mapping,
    load_compact_area_mapping,
)

HCMC_CONFIG_PATH = REPO_ROOT / "configs/areas/hcmc_m2.json"
PHU_AN_MODEL = REPO_ROOT / "data/flood/phu_an_2022/calibrated/model.json"
NHA_BE_MODEL = REPO_ROOT / "data/flood/nha_be_2022/calibrated/model.json"
THU_DAU_MOT_MODEL = REPO_ROOT / "data/flood/thu_dau_mot_2022/calibrated/model.json"

AS_OF = datetime(2026, 11, 21, 9, 0, tzinfo=timezone.utc)
VALID_AT = datetime(2026, 11, 21, 10, 30, tzinfo=timezone.utc)


class _DictRoadProvider:
    def __init__(self, payloads: dict[str, dict]) -> None:
        self._payloads = payloads

    def available_areas(self) -> tuple[str, ...]:
        return tuple(self._payloads.keys())

    def load_edges(self, area_id: str) -> dict:
        if area_id not in self._payloads:
            raise KeyError(area_id)
        return self._payloads[area_id]


def _make_road_edge(edge_id: str, lon: float, lat: float, elev_m: float, name: str = "Test Rd") -> dict:
    return {
        "edge_id": edge_id,
        "name": name,
        "road_elevation_m": elev_m,
        "elevation_source": "estimated",
        "vertical_datum": "Hon Dau",
        "road_structure_class": "ground",
        "elevation_uncertainty_m": 0.25,
        "geometry": {
            "type": "LineString",
            "coordinates": [[lon - 0.001, lat], [lon + 0.001, lat]],
        },
    }


def _make_mini_city_config() -> dict:
    return validate_area_config(
        {
            "area_id": "hcmc_test",
            "polygon_source": "synthetic",
            "polygon_version": "hcmc-test-v1",
            "polygon": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [106.40, 10.60],
                        [106.90, 10.60],
                        [106.90, 11.10],
                        [106.40, 11.10],
                        [106.40, 10.60],
                    ]
                ],
            },
            "projected_crs": "EPSG:32648",
            "grid_size_m": 5000,
            "grid_origin_m": [650000, 1170000],
            "max_grid_cells": 25000,
            "outside_area_policy": "no_data",
            "rain_window_hours": 1,
            "max_tide_gap_hours": 12,
            "forecast_max_lead_hours": 6,
            "parameter_version": "hcmc-test-b1-v1",
            "hydrology_mode": "b1_stateful",
            "b1_warmup_hours": 3.0,
            "b1_step_minutes": 15,
            "b1_recession_scale": 1.0,
            "allow_assumed_tide_datum": True,
            "forecast_location": {"latitude": 10.78, "longitude": 106.70},
            "forecast_locations": [
                {"id": "south", "latitude": 10.69, "longitude": 106.75},
                {"id": "center", "latitude": 10.80, "longitude": 106.71},
                {"id": "north", "latitude": 11.00, "longitude": 106.55},
            ],
            "tide_station": "Phu An",
            "tide_stations": {
                "phu_an": {
                    "station": "Phu An",
                    "model_path": str(PHU_AN_MODEL),
                    "latitude": 10.7745,
                    "longitude": 106.7068,
                },
                "nha_be": {
                    "station": "Nha Be",
                    "model_path": str(NHA_BE_MODEL),
                    "latitude": 10.6915,
                    "longitude": 106.7595,
                },
                "thu_dau_mot": {
                    "station": "Thu Dau Mot",
                    "model_path": str(THU_DAU_MOT_MODEL),
                    "latitude": 10.9760,
                    "longitude": 106.6470,
                },
            },
            "drainage_model": {
                "enabled": True,
                "method": "tide_rain_regime",
                "smooth_transition": True,
                "low_tide_capacity_mm_h": 27.5,
                "heavy_rain_threshold_mm_h": 70.0,
                "heavy_rain_saturation_mm_h": 80.0,
                "heavy_rain_capacity_mm_h": 22.5,
                "tide_choke_threshold_m": 1.32,
                "tide_full_block_m": 1.60,
                "high_tide_max_capacity_mm_h": 10.0,
                "high_tide_min_capacity_mm_h": 0.0,
                "tide_choke_full_freeboard_m": 0.5,
                "tide_choke_max_freeboard_m": 1.5,
            },
            "defaults": {
                "basin_connected": True,
                "drainage_capacity_mm_h": 27.5,
                "tide_to_road_offset_m": 0.89,
                "local_tide_transfer_id": "phu_an",
                "runoff_accumulation_ratio": 5.0,
            },
            "subregion_overrides": [
                {
                    "id": "cu_chi_highland",
                    "bbox": [106.40, 10.90, 106.65, 11.10],
                    "parameters": {
                        "basin_connected": False,
                        "drainage_capacity_mm_h": 30.0,
                        "local_tide_transfer_id": "thu_dau_mot",
                    },
                },
                {
                    "id": "south_nha_be",
                    "bbox": [106.65, 10.60, 106.90, 10.74],
                    "parameters": {
                        "basin_connected": True,
                        "drainage_capacity_mm_h": 24.0,
                        "local_tide_transfer_id": "nha_be",
                    },
                },
            ],
        }
    )


def test_hcmc_m2_config_validates_and_loads_real_tide_bank():
    cfg = load_area_config(HCMC_CONFIG_PATH)
    assert cfg["area_id"] == "hcmc"
    assert cfg["max_grid_cells"] == 50000
    locs = resolve_area_forecast_locations(cfg)
    assert len(locs) == 7
    assert len(cfg["tide_stations"]) == 3
    assert len(cfg["subregion_overrides"]) >= 4

    bank = MultiStationTideBank.from_config(cfg, as_of=AS_OF)
    assert bank is not None
    assert set(bank.station_ids) == {"phu_an", "nha_be", "thu_dau_mot"}

    # Evaluate across 6 hours: verify real calibrated stations show distinct amplitudes/phases
    times = [AS_OF + timedelta(minutes=30 * k) for k in range(13)]
    mat = bank.predict_matrix(times, as_of=AS_OF)
    assert len(mat) == 13
    pa_idx = bank.station_ids.index("phu_an")
    nb_idx = bank.station_ids.index("nha_be")
    tdm_idx = bank.station_ids.index("thu_dau_mot")
    pa_vals = np.array([row[pa_idx] for row in mat], dtype=np.float64)
    nb_vals = np.array([row[nb_idx] for row in mat], dtype=np.float64)
    tdm_vals = np.array([row[tdm_idx] for row in mat], dtype=np.float64)
    assert np.all(np.isfinite(pa_vals))
    assert np.all(np.isfinite(nb_vals))
    assert np.all(np.isfinite(tdm_vals))
    # Distinct calibrated models must not collapse to identical predictions
    assert np.max(np.abs(nb_vals - pa_vals)) > 0.05
    assert np.max(np.abs(tdm_vals - pa_vals)) > 0.05

    # Vectorized station assignment: explicit override beats nearest coordinate
    idx_arr = bank.station_indices_for_edges(
        explicit_ids=[None, None, "thu_dau_mot"],
        mid_lats=np.array([10.69, 10.98, 10.69]),
        mid_lons=np.array([106.76, 106.65, 106.76]),
    )
    assert int(idx_arr[0]) == nb_idx
    assert int(idx_arr[1]) == tdm_idx
    assert int(idx_arr[2]) == tdm_idx


def test_max_grid_cells_and_gzip_compact_cache_roundtrip(tmp_path):
    cfg = _make_mini_city_config()
    cfg["grid_size_m"] = 500
    cfg["max_grid_cells"] = 15000
    roads = {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "area_id": "hcmc_test",
        "graph_version": "test-v1",
        "edges": [
            _make_road_edge("e1", 106.70, 10.78, 1.5),
            _make_road_edge("e2", 106.52, 10.98, 1.5),
        ],
    }
    # With the legacy 10,000 cap, a 55x55 km 500 m grid (~12,100 cells) fails;
    # raising max_grid_cells to 15,000 allows city-wide zoning to succeed.
    cfg_small_cap = {**cfg, "max_grid_cells": 10000}
    with pytest.raises(ValueError, match="Grid exceeds 10,000 cells"):
        build_area_mapping(cfg_small_cap, roads, cache_dir=tmp_path / "fail")

    mapping = build_area_mapping(cfg, roads, cache_dir=tmp_path)
    assert len(mapping["zones"]) >= 2
    compact = load_compact_area_mapping(cfg, roads, tmp_path)
    assert compact is not None
    assert len(compact["edge_lengths"]) == 2

    # Verify .compact.json.gz roundtrip when saved in gzip format
    plain_path = tmp_path / f"{mapping['mapping_version']}.compact.json"
    gz_path = tmp_path / f"{mapping['mapping_version']}.compact.json.gz"
    raw = plain_path.read_bytes()
    gz_path.write_bytes(gzip.compress(raw))
    plain_path.unlink()
    compact_gz = load_compact_area_mapping(cfg, roads, tmp_path)
    assert compact_gz is not None
    assert compact_gz["edge_lengths"] == compact["edge_lengths"]


def test_batched_open_meteo_grid_capture_and_idw_vectorized_parity(tmp_path):
    cfg = _make_mini_city_config()
    locs = resolve_area_forecast_locations(cfg)
    url = multi_location_forecast_url(locs)
    assert "10.690000" in url and "10.800000" in url and "11.000000" in url
    assert "106.750000" in url and "106.710000" in url and "106.550000" in url

    # Build a synthetic batched Open-Meteo response (list of 3 locations) with distinct rain rates
    hours = [(AS_OF + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(-3, 7)]
    rain_profiles = [
        [60.0] * len(hours),  # south: heavy storm
        [20.0] * len(hours),  # center: moderate rain
        [0.0] * len(hours),   # north: dry
    ]
    fake_payload = [
        {
            "latitude": lat,
            "longitude": lon,
            "utc_offset_seconds": 0,
            "hourly_units": {"time": "iso8601", "precipitation": "mm"},
            "hourly": {"time": hours, "precipitation": prof},
        }
        for (_, lat, lon), prof in zip(locs, rain_profiles)
    ]

    norm = normalize_multi(fake_payload, "forecast")
    assert len(norm) == 3
    capture_path = capture_rain_grid(
        locs,
        tmp_path / "rain_grid",
        available_at=AS_OF,
        fetcher=lambda _u: fake_payload,
    )
    selected, meta = select_rain_grid([capture_path], AS_OF)
    assert len(selected) == 3
    assert meta["point_count"] == 3

    # Verify IDW weights sum to 1 and pinpoint exact rain value when colocated
    w = compute_idw_weights(
        np.array([10.69, 10.80, 11.00]),
        np.array([106.75, 106.71, 106.55]),
        [(lat, lon) for _, lat, lon in locs],
    )
    np.testing.assert_allclose(w.sum(axis=1), 1.0, rtol=1e-5)
    assert w[0, 0] > 0.999
    assert w[2, 2] > 0.999

    # Build FutureFloodForecaster with multi-point rain grid + 3-station tide bank + subregion overrides
    roads = {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "area_id": "hcmc_test",
        "graph_version": "hcmc-test-g1",
        "edges": [
            _make_road_edge("e_south", 106.75, 10.69, 1.40, "Huynh Tan Phat"),
            _make_road_edge("e_center", 106.71, 10.80, 1.50, "Ung Van Khiem"),
            _make_road_edge("e_highland", 106.55, 11.00, 1.40, "Cu Chi Highland"),
        ],
    }
    provider = _DictRoadProvider({"hcmc_test": roads})

    for hydro_mode in ("b0", "b1_stateful"):
        fc = FutureFloodForecaster(
            config=cfg,
            road_provider=provider,
            as_of=AS_OF,
            rain_source="open-meteo",
            rain_forecasts=[capture_path],
            apply_rain_bias=False,
            output=tmp_path / f"out_{hydro_mode}",
            preload_area=True,
            enforce_as_of_not_future=False,
            hydrology_mode=hydro_mode,
        )
        assert len(fc.tide_station_ids) == 3
        assert len(fc.rain_point_coords) == 3

        # Single-edge vs full vectorized parity
        vec_depths, vec_valid = fc.depth_arrays_at(VALID_AT)
        assert bool(np.all(vec_valid))
        for idx, eid in enumerate(fc.edge_ids):
            single = fc.predict_edge(eid, VALID_AT)
            assert single.h_water_m is not None
            np.testing.assert_allclose(vec_depths[idx], single.h_water_m, rtol=1e-6, atol=1e-6)

        # Verify highland subregion_override (basin_connected=False) has zero tidal depth
        highland_fc = fc.predict_edge("e_highland", VALID_AT)
        assert highland_fc.tidal_depth_m == pytest.approx(0.0)
        assert highland_fc.rainfall_mm == pytest.approx(0.0, abs=0.5)

        # Verify south edge receives ~60 mm heavy storm rain & floods more than dry highland
        south_fc = fc.predict_edge("e_south", VALID_AT)
        assert south_fc.rainfall_mm is not None and south_fc.rainfall_mm > 55.0
        assert south_fc.h_water_m is not None and highland_fc.h_water_m is not None
        assert south_fc.h_water_m > highland_fc.h_water_m

        # Verify subset_indices exact parity with full-graph depth_arrays_at
        sub_idx = np.array([0, 2], dtype=np.int64)
        sub_depths, sub_valid = fc.depth_arrays_at(VALID_AT, subset_indices=sub_idx)
        assert bool(sub_valid[0]) and bool(sub_valid[2]) and not bool(sub_valid[1])
        assert np.isnan(sub_depths[1])
        np.testing.assert_allclose(sub_depths[sub_idx], vec_depths[sub_idx], rtol=1e-7, atol=1e-7)


def test_citywide_forecaster_lru_tiles_and_fabdem_direct_fallback(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_bounds

    # Create a synthetic GeoTIFF DEM covering HCMC test box (106.40..106.90, 10.60..11.10)
    # Uniformly low elevation (1.20 m) so tidal vs highland behavior is cleanly distinguished by subregion_overrides
    dem_path = tmp_path / "synthetic_hcmc_fabdem.tif"
    dem_data = np.full((100, 100), 1.20, dtype=np.float32)
    transform = from_bounds(106.40, 10.60, 106.90, 11.10, 100, 100)
    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        height=100,
        width=100,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        nodata=-9999.0,
    ) as dst:
        dst.write(dem_data, 1)

    sampler = FABDEMSampler(dem_path)
    assert sampler.available
    assert sampler.sample_elevation(10.70, 106.75) == pytest.approx(1.20, abs=1e-3)
    assert sampler.sample_elevation(21.00, 105.80) is None  # Hanoi: outside DEM
    sampler.close()

    # Build 3 small district tiles to test STRtree + LRU eviction with max_loaded_areas=2
    def _tile_cfg(area_id: str, minx: float, miny: float, maxx: float, maxy: float) -> dict:
        return validate_area_config(
            {
                "area_id": area_id,
                "polygon_source": "synthetic",
                "polygon_version": f"{area_id}-v1",
                "polygon": {
                    "type": "Polygon",
                    "coordinates": [[[minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy], [minx, miny]]],
                },
                "projected_crs": "EPSG:32648",
                "grid_size_m": 1000,
                "grid_origin_m": [685000, 1190000],
                "outside_area_policy": "no_data",
                "rain_window_hours": 1,
                "max_tide_gap_hours": 12,
                "parameter_version": f"{area_id}-b1-v1",
                "hydrology_mode": "b1_stateful",
                "allow_assumed_tide_datum": True,
                "defaults": {
                    "basin_connected": True,
                    "drainage_capacity_mm_h": 27.5,
                    "tide_to_road_offset_m": 0.89,
                    "local_tide_transfer_id": "identity",
                    "runoff_accumulation_ratio": 5.0,
                },
            }
        )

    tile_a = _tile_cfg("tile_a", 106.70, 10.78, 106.74, 10.82)
    tile_b = _tile_cfg("tile_b", 106.75, 10.78, 106.79, 10.82)
    tile_c = _tile_cfg("tile_c", 106.80, 10.78, 106.84, 10.82)
    roads_by_tile = {
        "tile_a": {"schema_version": "1.0", "crs": "EPSG:4326", "area_id": "tile_a", "graph_version": "ta-1", "edges": [_make_road_edge("ta_1", 106.72, 10.80, 1.35)]},
        "tile_b": {"schema_version": "1.0", "crs": "EPSG:4326", "area_id": "tile_b", "graph_version": "tb-1", "edges": [_make_road_edge("tb_1", 106.77, 10.80, 1.35)]},
        "tile_c": {"schema_version": "1.0", "crs": "EPSG:4326", "area_id": "tile_c", "graph_version": "tc-1", "edges": [_make_road_edge("tc_1", 106.82, 10.80, 1.35)]},
    }

    rain_grid = [
        ("south", 10.69, 106.75, {AS_OF + timedelta(hours=h): 45.0 for h in range(-3, 6)}),
        ("center", 10.80, 106.71, {AS_OF + timedelta(hours=h): 35.0 for h in range(-3, 6)}),
        ("north", 11.00, 106.55, {AS_OF + timedelta(hours=h): 0.0 for h in range(-3, 6)}),
    ]

    city = CitywideFloodForecaster(
        city_config=_make_mini_city_config(),
        as_of=AS_OF,
        tile_configs=[tile_a, tile_b, tile_c],
        road_provider=_DictRoadProvider(roads_by_tile),
        rain_grid_series=rain_grid,
        dem_path=dem_path,
        max_loaded_areas=2,
        output=tmp_path / "city_out",
        enforce_as_of_not_future=False,
    )

    assert city.available_tile_ids == ("tile_a", "tile_b", "tile_c")
    assert city.locate_area(10.80, 106.72) == "tile_a"
    assert city.locate_area(10.70, 106.75) is None  # outside M2 tiles -> FABDEM fallback

    # Trigger LRU eviction: load tile_a, tile_b, then tile_c -> tile_a should be evicted
    city.get_tile("tile_a")
    city.get_tile("tile_b")
    assert city.loaded_areas == ("tile_a", "tile_b")
    city.get_tile("tile_c")
    assert city.loaded_areas == ("tile_b", "tile_c")

    # 1. Point inside M2 tile -> uses M2 road graph
    pt_tile = city.predict_point(10.80, 106.77, VALID_AT)
    assert pt_tile.data_status == "AVAILABLE"
    assert pt_tile.source_area_id == "tile_b"
    assert pt_tile.edge_id == "tb_1"

    # 2. Point outside M2 tiles in South Saigon -> uses FABDEM-direct + Nha Be tide station
    pt_south = city.predict_point(10.69, 106.75, VALID_AT)
    assert pt_south.data_status == "AVAILABLE"
    assert pt_south.model_status == "UNCALIBRATED_FABDEM_DIRECT"
    assert pt_south.tide_station_id == "nha_be"
    assert pt_south.basin_connected is True
    assert pt_south.h_water_m is not None and pt_south.h_water_m > 0.0
    assert pt_south.h_p10_m is not None and pt_south.h_p50_m is not None and pt_south.h_p90_m is not None
    assert pt_south.h_p10_m <= pt_south.h_p50_m <= pt_south.h_p90_m

    # 3. Point outside M2 tiles in Cu Chi highlands -> basin_connected=False, dry rain -> 0.0 m depth
    pt_high = city.predict_point(11.00, 106.55, VALID_AT)
    assert pt_high.data_status == "AVAILABLE"
    assert pt_high.model_status == "UNCALIBRATED_FABDEM_DIRECT"
    assert pt_high.basin_connected is False
    assert pt_high.tidal_depth_m == pytest.approx(0.0)
    assert pt_high.h_water_m == pytest.approx(0.0, abs=1e-4)

    # 4. Polyline spanning M2 tile_b -> South Saigon FABDEM-direct -> Hybrid summary
    poly = city.predict_polyline(
        [(10.80, 106.77), (10.69, 106.75)],
        [VALID_AT, VALID_AT + timedelta(minutes=25)],
        h_safe_m=0.15,
        sample_step_m=2000.0,
    )
    assert poly.total_sample_count >= 5
    assert poly.max_depth_m is not None and poly.max_depth_m > 0.0
    assert poly.model_status == "HYBRID_M2_AND_FABDEM_DIRECT"
    assert "m2:tile_b" in poly.coverage_sources
    assert "UNCALIBRATED_FABDEM_DIRECT" in poly.coverage_sources

    # 5. Multi-tile flood_map_in_radius with subset_indices
    fmap = city.flood_map_in_radius(10.80, 106.75, 5000.0, VALID_AT, min_depth_m=0.0)
    assert set(fmap["areas_queried"]) >= {"tile_a", "tile_b"}

    city.dem_sampler.close()


def test_road_provider_read_only_and_subdirectory_manifest(tmp_path):
    sub_dir = tmp_path / "q7"
    sub_dir.mkdir()
    road_payload = {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "area_id": "q7",
        "graph_version": "sha256:abc123",
        "edges": [_make_road_edge("q7_1", 106.73, 10.73, 1.4)],
    }
    gz_bytes = gzip.compress(json.dumps(road_payload).encode("utf-8"))
    (sub_dir / "q7.road_input.json.gz").write_bytes(gz_bytes)
    road_hash = hashlib.sha256(gz_bytes).hexdigest()
    manifest = [
        {
            "area_id": "q7",
            "files": {
                "q7.road_input.json.gz": road_hash,
                "q7.graphml.gz": "abc123",
            },
        }
    ]
    (sub_dir / "summary.json").write_text(json.dumps(manifest), encoding="utf-8")

    prov = M2RoadProvider(tmp_path)
    assert "q7" in prov.available_areas()
    ro1 = prov.load_edges("q7", read_only=True)
    ro2 = prov.load_edges("q7", read_only=True)
    assert ro1 is ro2  # zero-copy cached dict
    rw = prov.load_edges("q7", read_only=False)
    assert rw is not ro1


def test_citywide_demo_hydrology_has_multi_district_basins():
    snap_bt = compute_hydrology_snapshot("2026-11-21", "17:30", area_id="binh_thanh")
    snap_hc = compute_hydrology_snapshot("2026-11-21", "17:30", area_id="hcmc")
    assert len(snap_bt["zones"]) == 5
    assert len(snap_hc["zones"]) == len(CITYWIDE_HYDROLOGY_BASINS)
    assert len(snap_hc["zones"]) >= 12
