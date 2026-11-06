from copy import deepcopy
from pathlib import Path
import unittest

from src.flood_predictor.area_config import load_area_config, read_json, validate_area_config
from src.flood_predictor.road_input import validate_road_input
from src.flood_predictor.road_provider import FixtureRoadProvider, M2RoadProvider

ROOT = Path(__file__).resolve().parents[2]


class RoadContractTests(unittest.TestCase):
    def setUp(self):
        self.payload = read_json(ROOT / "tests/fixtures/area_roads.json")

    def test_valid_payload_and_provider_area_match(self):
        self.assertEqual(len(validate_road_input(self.payload)["edges"]), 10)
        provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")
        self.assertEqual(provider.load_edges("binh_thanh_demo"), self.payload)
        with self.assertRaisesRegex(ValueError, "area_id"):
            provider.load_edges("different_area")

    def test_m2_unsupported_area_and_empty_input_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, "area_id=binh_thanh"):
            M2RoadProvider().load_edges("other_area")
        self.payload["edges"] = []
        with self.assertRaisesRegex(ValueError, "EMPTY_ROAD_INPUT"):
            validate_road_input(self.payload)

    def test_m2_loads_enriched_export_with_height_and_structure_provenance(self):
        roads = M2RoadProvider().load_edges("binh_thanh")
        edges = roads["edges"]
        self.assertEqual(roads["elevation_metadata"]["vertical_datum"], "EGM2008")
        self.assertTrue(roads["graph_version"].startswith("sha256:"))
        self.assertGreater(sum(edge["road_elevation_m"] is not None for edge in edges), 20_000)
        structures = [edge for edge in edges if edge["elevation_reason"] == "structure_requires_survey"]
        self.assertTrue(structures)
        self.assertTrue(all(edge["road_elevation_m"] is None for edge in structures))

    def test_m2_area_config_uses_district_feature_from_committed_boundary(self):
        config = load_area_config(ROOT / "configs/areas/binh_thanh_m2.json")
        boundary = read_json(ROOT / "data/graphs/binh_thanh_boundary.geojson")
        district = next(f for f in boundary["features"] if f["properties"]["role"] == "district")
        self.assertEqual(config["area_id"], "binh_thanh")
        self.assertEqual(config["polygon_source"], "provided")
        self.assertEqual(config["polygon"], district["geometry"])
        self.assertTrue(config["allow_assumed_tide_datum"])
        self.assertAlmostEqual(config["defaults"]["tide_to_road_offset_m"], .89)

    def test_structural_errors_are_not_silently_dropped(self):
        patches = [{"edge_id": "demo-b"}, {"road_elevation_m": float("nan")},
                   {"road_elevation_m": True}, {"elevation_source": "missing"},
                   {"vertical_datum": ""}, {"road_structure_class": "boat"},
                   {"geometry": {"type": "Point", "coordinates": [106.7, 10.8]}},
                   {"geometry": {"type": "LineString", "coordinates": [[181, 10], [182, 11]]}},
                   {"geometry": {"type": "LineString", "coordinates": [[106, 10], [106, 10]]}},
                   {"geometry": {"type": "LineString", "coordinates": [[106, 10, 2], [107, 11, 3]]}}]
        for patch in patches:
            payload = deepcopy(self.payload)
            payload["edges"][0].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_road_input(payload)
        self.payload["crs"] = "EPSG:3857"
        with self.assertRaisesRegex(ValueError, "4326"):
            validate_road_input(self.payload)

    def test_physical_identity_requires_matching_geometry_and_attributes(self):
        self.payload["edges"][7]["road_elevation_m"] = 2
        with self.assertRaisesRegex(ValueError, "physical_segment_id"):
            validate_road_input(self.payload)

    def test_missing_and_unknown_are_valid_not_zero(self):
        row = self.payload["edges"][6]
        self.assertIsNone(validate_road_input(self.payload)["edges"][6]["road_elevation_m"])
        row["vertical_datum"] = "unknown"
        row["road_structure_class"] = "unknown"
        validate_road_input(self.payload)

    def test_config_rejects_degree_grid_bad_projection_and_bad_model_params(self):
        config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
        for patch in ({"projected_crs": "EPSG:4326"}, {"grid_size_m": 0},
                      {"grid_size_m": float("inf")}, {"area_id": "../escape"},
                      {"defaults": {"basin_connected": 1}},
                      {"defaults": {"local_tide_transfer_id": "made-up"}},
                      {"defaults": {"drainage_capacity_mm_h": -1}}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_area_config({**config, **patch})


if __name__ == "__main__":
    unittest.main()
