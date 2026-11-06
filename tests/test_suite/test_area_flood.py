from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from pyproj import Transformer

from src.flood_predictor.area import run_area
from src.flood_predictor.area_config import load_area_config, read_json
from src.flood_predictor.area_inputs import prepare_area_inputs
from src.flood_predictor.open_meteo import DataError
from src.flood_predictor.response_groups import predict_area
from src.flood_predictor.road_provider import FixtureRoadProvider
from src.flood_predictor.snapshot import lookup_edge_depth, publish_snapshot
from src.flood_predictor.water_depth import calculate_h_water
from src.flood_predictor.zoning import build_area_mapping

ROOT = Path(__file__).resolve().parents[2]
AT = "2026-02-21T07:00:00+07:00"


class AreaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
        self.roads = read_json(ROOT / "tests/fixtures/area_roads.json")
        self.mapping = build_area_mapping(self.config, self.roads)
        self.rain = ROOT / "tests/fixtures/area_rain.json"
        self.tide = ROOT / "tests/fixtures/area_phu_an_observed.csv"
        self.weather = read_json(self.rain)
        self.zone_by_point = {
            (z["representative_lat"], z["representative_lon"]): z["zone_id"]
            for z in self.mapping["zones"]
        }
        self.inputs = prepare_area_inputs(self.mapping, self.config, at=AT,
                                          fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=self.tide)

    def fetch_rain(self, url, on_attempt):
        # The test transport returns fixture responses; the production loader only uses Open-Meteo.
        request = urlsplit(url)
        self.assertEqual(request.netloc, "archive-api.open-meteo.com")
        self.assertEqual(request.path, "/v1/archive")
        query = parse_qs(request.query)
        self.assertEqual(query["models"], ["ecmwf_ifs"])
        point = (float(query["latitude"][0]), float(query["longitude"][0]))
        zone = self.zone_by_point[point]
        key = self.weather["zone_sources"].get(zone, self.weather["default_source"])
        on_attempt()
        raw = deepcopy(self.weather["sources"][key])
        raw["hourly"]["precipitation"] = [v + 1 for v in raw["hourly"]["rain"]]
        return raw

    def test_synthetic_rain_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "requires Open-Meteo"):
            prepare_area_inputs(self.mapping, self.config, at=AT, rain_source="fixture",
                                phu_an_csv=self.tide, fetcher=self.fetch_rain)
        with self.assertRaisesRegex(ValueError, "requires Open-Meteo"):
            self.result({**self.inputs, "rain_source": "fixture"})

    def point(self, x, y):
        ox, oy = self.config["grid_origin_m"]
        return list(Transformer.from_crs(32648, 4326, always_xy=True).transform(ox + x, oy + y))

    def one_road(self, coordinates, multi=False):
        row = deepcopy(self.roads["edges"][0])
        row["geometry"] = {"type": "MultiLineString" if multi else "LineString", "coordinates": coordinates}
        return {**self.roads, "edges": [row]}

    def result(self, inputs=None, config=None, **kwargs):
        return predict_area(self.mapping, inputs or self.inputs, config or self.config, **kwargs)

    def test_predict_area_with_runoff_accumulation_ratio(self):
        cfg_default = deepcopy(self.config)
        cfg_scaled = deepcopy(self.config)
        cfg_scaled["defaults"]["runoff_accumulation_ratio"] = 4.0

        res_default = self.result(config=cfg_default)
        res_scaled = self.result(config=cfg_scaled)

        p_def = next(f["properties"] for f in res_default["edge_pieces"]["features"] if f["properties"]["parent_edge_id"] == "demo-d")
        p_scale = next(f["properties"] for f in res_scaled["edge_pieces"]["features"] if f["properties"]["parent_edge_id"] == "demo-d")

        self.assertAlmostEqual(p_scale["rain_ponding_m"], p_def["rain_ponding_m"] * 4.0, places=4)
        self.assertAlmostEqual(p_scale["h_water_m"], p_def["h_water_m"] * 4.0, places=4)
        self.assertEqual(p_scale["parameter_provenance"]["runoff_accumulation_ratio"], "area_default")

    def test_length_conservation_cross_cells_and_boundary_single_owner(self):
        for edge_id, lengths in self.mapping["edge_lengths"].items():
            self.assertAlmostEqual(sum(p["length_m"] for p in self.mapping["pieces"] if p["parent_edge_id"] == edge_id),
                                   lengths["total_length_m"], places=4)
        cross = [p for p in self.mapping["pieces"] if p["parent_edge_id"] == "demo-e"]
        self.assertEqual(len(cross), 3)
        boundary = self.one_road([self.point(500, 20), self.point(500, 450)])
        mapped = build_area_mapping(self.config, boundary)
        self.assertEqual(len(mapped["pieces"]), 1)
        self.assertEqual(mapped["pieces"][0]["zone_id"], "z_0_0")
        self.assertAlmostEqual(mapped["pieces"][0]["length_m"], 430, places=4)

    def test_multiline_holes_and_outside_area_retained(self):
        roads = self.one_road([[self.point(100, 100), self.point(300, 100)],
                              [self.point(700, 700), self.point(900, 700)]], multi=True)
        mapped = build_area_mapping(self.config, roads)
        self.assertAlmostEqual(sum(p["length_m"] for p in mapped["pieces"]), 400, places=4)
        config = deepcopy(self.config)
        config["polygon"]["coordinates"].append([self.point(200, 50), self.point(250, 50),
                                                  self.point(250, 150), self.point(200, 150), self.point(200, 50)])
        mapped = build_area_mapping(config, roads)
        self.assertAlmostEqual(mapped["edge_lengths"]["demo-a"]["outside_length_m"], 50, places=4)
        # Existing source assignments still cover the two active cells.
        result = predict_area(mapped, self.inputs, config)
        edge = result["edge_depths"][0]
        self.assertIsNone(edge["h_water_m"])
        self.assertIn("OUTSIDE_AREA", edge["reason_codes"])
        self.assertAlmostEqual(edge["known_length_fraction"], .875, places=4)
        outside = build_area_mapping(self.config, self.one_road([self.point(-400, 100), self.point(-100, 100)]))
        row = predict_area(outside, self.inputs, self.config)["edge_depths"][0]
        self.assertEqual(row["known_length_fraction"], 0)
        self.assertEqual(row["data_status"], "NO_DATA")

    def test_mapping_cache_invalidates_graph_geometry_and_grid(self):
        cold = build_area_mapping(self.config, self.roads, self.directory)
        warm = build_area_mapping(self.config, self.roads, self.directory)
        self.assertFalse(cold["cache_hit"])
        self.assertTrue(warm["cache_hit"])
        for config, roads in (({**self.config, "grid_size_m": 250}, self.roads),
                              (self.config, {**self.roads, "graph_version": "new"})):
            changed = build_area_mapping(config, roads, self.directory)
            self.assertNotEqual(cold["mapping_version"], changed["mapping_version"])
        roads = deepcopy(self.roads)
        roads["edges"][1]["road_elevation_m"] += .01
        self.assertNotEqual(build_area_mapping(self.config, roads)["mapping_version"], cold["mapping_version"])

    def test_grouped_result_matches_independent_baseline_per_piece(self):
        result = self.result()
        for feature in result["edge_pieces"]["features"]:
            p = feature["properties"]
            if p["effective_parameters"]["road_elevation_m"] is None:
                self.assertIsNone(p["h_water_m"])
                continue
            args = {k: v for k, v in p["effective_parameters"].items() if k != "local_tide_transfer_id"}
            expected = calculate_h_water(**args, tide_level_m=1.5, duration_hours=1,
                         rainfall_mm=self.inputs["rain_sources"][p["rain_source_key"]]["rainfall_mm"])
            self.assertEqual(p["h_water_m"], expected.h_water_m)
        by_id = {row["edge_id"]: row for row in result["edge_depths"]}
        self.assertAlmostEqual(by_id["demo-a"]["h_water_m"], .321)
        self.assertAlmostEqual(by_id["demo-e"]["h_water_m"], .341)
        self.assertAlmostEqual(by_id["demo-d"]["h_water_m"], .021)
        self.assertIsNone(by_id["demo-missing"]["h_water_m"])
        self.assertEqual(result["metrics"]["edge_count_returned"], 10)
        self.assertLess(result["metrics"]["formula_evaluation_count"], result["metrics"]["piece_count"])

    def test_bridge_unknown_and_exact_elevation_grouping(self):
        result = self.result()
        groups = {f["properties"]["parent_edge_id"]: f["properties"]["response_group_id"] for f in result["edge_pieces"]["features"]}
        self.assertEqual(groups["demo-a"], groups["demo-b"])
        self.assertNotEqual(groups["demo-c"], groups["demo-bridge"])
        self.assertNotEqual(groups["demo-unknown-1"], groups["demo-unknown-2"])
        roads = deepcopy(self.roads)
        roads["edges"][1]["road_elevation_m"] += 1e-10
        result = predict_area(build_area_mapping(self.config, roads), self.inputs, self.config)
        self.assertEqual(result["metrics"]["response_group_count"], 10)

    def test_partial_source_does_not_publish_full_edge_or_zone_depth(self):
        inputs = deepcopy(self.inputs)
        inputs["rain_sources"][inputs["zone_rain_sources"]["z_1_1"]]["rainfall_mm"] = None
        result = self.result(inputs)
        edge = next(e for e in result["edge_depths"] if e["edge_id"] == "demo-e")
        self.assertIsNone(edge["h_water_m"])
        self.assertAlmostEqual(edge["known_max_depth_m"], .321)
        self.assertGreater(edge["known_length_fraction"], 0)
        self.assertLess(edge["known_length_fraction"], 1)
        self.assertIn("MISSING_RAIN", edge["reason_codes"])
        zone = next(f["properties"] for f in result["zone_summary"]["features"] if f["properties"]["zone_id"] == "z_1_1")
        self.assertIsNone(zone["h_max_m"])

    def test_deduplicate_declared_reverse_edge_not_unknown_coincident_roads(self):
        result = self.result()
        zones = {f["properties"]["zone_id"]: f["properties"] for f in result["zone_summary"]["features"]}
        z = zones["z_0_0"]
        directed = sum(p["length_m"] for p in self.mapping["pieces"] if p["zone_id"] == "z_0_0")
        self.assertAlmostEqual(z["total_length_m"], directed - 280, places=4)
        self.assertEqual(z["length_unit_count"], z["edge_count"] - 1)
        self.assertEqual(zones["z_0_1"]["edge_count"], zones["z_0_1"]["length_unit_count"])

    def test_parameter_override_precedence_and_explicit_elevation_mode(self):
        config = deepcopy(self.config)
        config["zone_overrides"] = {"z_0_0": {"drainage_capacity_mm_h": 10, "assumed_elevation_m": 1.6}}
        config["edge_overrides"]["demo-b"] = {"drainage_capacity_mm_h": 5, "assumed_elevation_m": 1.4}
        result = self.result(config=config, elevation_mode="assumed")
        p = next(f["properties"] for f in result["edge_pieces"]["features"] if f["properties"]["parent_edge_id"] == "demo-b")
        self.assertAlmostEqual(p["h_water_m"], .116)
        self.assertEqual(p["parameter_provenance"]["drainage_capacity_mm_h"], "edge:demo-b")
        missing = next(e for e in result["edge_depths"] if e["edge_id"] == "demo-missing")
        self.assertIsNotNone(missing["h_water_m"])
        config["edge_overrides"]["demo-b"]["assumed_elevation_m"] = None
        self.assertIsNone(next(e for e in self.result(config=config, elevation_mode="assumed")["edge_depths"] if e["edge_id"] == "demo-b")["h_water_m"])

    def test_dry_rain_window_does_not_erase_tidal_flooding(self):
        inputs = deepcopy(self.inputs)
        for source in inputs["rain_sources"].values():
            source["rainfall_mm"] = 0
        inputs["rain_window_hours"] = 12
        result = self.result(inputs)
        by_id = {e["edge_id"]: e for e in result["edge_depths"]}
        self.assertAlmostEqual(by_id["demo-a"]["h_water_m"], .3)
        self.assertEqual(by_id["demo-d"]["h_water_m"], 0)
        inputs["tide_level_m"] = None
        by_id = {e["edge_id"]: e for e in self.result(inputs)["edge_depths"]}
        self.assertIsNone(by_id["demo-a"]["h_water_m"])
        self.assertEqual(by_id["demo-d"]["h_water_m"], 0)

    def test_future_forecast_and_forecast_csv_cannot_leak_into_historical_mode(self):
        for kwargs in ({"mode": "forecast", "at": AT}, {"at": "2999-01-01T00:00:00+00:00"},
                       {"at": "2026-02-21T00:00:00"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                prepare_area_inputs(self.mapping, self.config, fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=self.tide, **kwargs)
        path = self.directory / "forecast.csv"
        path.write_text(self.tide.read_text(encoding="utf-8").replace(",observed,", ",forecast,"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not forecasts"):
            prepare_area_inputs(self.mapping, self.config, at=AT, fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=path)

    def test_live_sources_cache_and_identity_revision(self):
        raw = read_json(self.rain)["sources"]["rain-west"]
        calls = []
        def fetcher(url, on_attempt):
            calls.append(url)
            on_attempt()
            return deepcopy(raw)
        kwargs = dict(at=AT, rain_source="open-meteo", phu_an_csv=self.tide,
                      cache_dir=self.directory, fetcher=fetcher, request_pause_s=0)
        cold = prepare_area_inputs(self.mapping, self.config, **kwargs)
        warm = prepare_area_inputs(self.mapping, self.config, **kwargs)
        self.assertEqual(cold["metrics"]["api_request_count"], 4)
        self.assertEqual(cold["metrics"]["rain_source_count"], 4)  # No unsafe dedup by equal values or returned coords.
        self.assertEqual(warm["metrics"]["api_request_count"], 0)
        self.assertEqual(warm["metrics"]["rain_cache_hits"], 4)
        refreshed = prepare_area_inputs(self.mapping, self.config, data_revision="new", **kwargs)
        self.assertEqual(refreshed["metrics"]["api_request_count"], 4)
        self.assertEqual(len(calls), 8)

    def test_source_failure_is_missing_not_dry(self):
        def fetcher(url, on_attempt):
            on_attempt()
            raise DataError("Simulated unavailable source")
        inputs = prepare_area_inputs(self.mapping, self.config, at=AT, rain_source="open-meteo",
                                     phu_an_csv=self.tide, fetcher=fetcher, request_pause_s=0)
        self.assertTrue(all(row["rainfall_mm"] is None for row in inputs["rain_sources"].values()))
        self.assertEqual(self.result(inputs)["metrics"]["edge_count_with_depth"], 0)

    def test_partial_hour_requires_next_endpoint_and_warmup_is_complete(self):
        config = {**self.config, "rain_window_hours": 12}
        inputs = prepare_area_inputs(self.mapping, config, at=AT, fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=self.tide)
        self.assertEqual(sorted(source["rainfall_mm"] for source in inputs["rain_sources"].values()), [32, 32, 52, 52])
        inputs = prepare_area_inputs(self.mapping, self.config, at="2026-02-21T07:30:00+07:00",
                                     fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=self.tide)
        self.assertEqual(sorted(source["rainfall_mm"] for source in inputs["rain_sources"].values()), [16, 16, 31, 31])
        inputs = prepare_area_inputs(self.mapping, {**config, "rain_window_hours": 24}, at=AT,
                                     fetcher=self.fetch_rain, request_pause_s=0, phu_an_csv=self.tide)
        self.assertTrue(all(row["rainfall_mm"] is None for row in inputs["rain_sources"].values()))

    def test_snapshot_integrity_lookup_and_atomic_failure_keeps_latest(self):
        predictions = self.result()
        kwargs = dict(road_source="fixture", elevation_mode="provided")
        path, manifest = publish_snapshot(self.directory, self.config, self.mapping, self.inputs, predictions, **kwargs)
        self.assertEqual(manifest["status"], "PARTIAL")
        self.assertAlmostEqual(lookup_edge_depth(path, "demo-a")["h_water_m"], .321)
        with self.assertRaises(KeyError):
            lookup_edge_depth(path, "missing-edge")
        pointer = self.directory / self.config["area_id"] / "latest.json"
        previous = pointer.read_bytes()
        for name, metadata in manifest["artifacts"].items():
            self.assertEqual(hashlib.sha256((path / name).read_bytes()).hexdigest(), metadata["sha256"])
        with patch("src.flood_predictor.snapshot.export_map", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                publish_snapshot(self.directory, self.config, self.mapping, self.inputs, self.result(), **kwargs)
        self.assertEqual(pointer.read_bytes(), previous)
        self.assertTrue((path / "map.html").exists())
        (path / "edge_depths.json").write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "integrity"):
            lookup_edge_depth(path, "demo-a")

    def test_run_area_integration_and_fail_validation_before_weather(self):
        provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")
        kwargs = dict(config=self.config, road_provider=provider, at=AT, output=self.directory,
                      fetcher=self.fetch_rain, phu_an_csv=self.tide)
        result = run_area(**kwargs)
        self.assertTrue(Path(result["map_path"]).exists())
        self.assertEqual(result["manifest"]["metrics"]["edge_count_returned"], 10)
        with patch("src.flood_predictor.area.prepare_area_inputs") as prepare:
            config = deepcopy(self.config)
            config["edge_overrides"]["typo"] = {"basin_connected": False}
            with self.assertRaisesRegex(ValueError, "Unknown IDs"):
                run_area(**{**kwargs, "config": config})
            prepare.assert_not_called()


if __name__ == "__main__":
    unittest.main()
