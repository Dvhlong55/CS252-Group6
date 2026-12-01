import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.water_depth import (
    HistoricalWaterEstimator,
    calculate_h_water,
    effective_drainage_capacity_mm_h,
    validate_drainage_model,
)


class FormulaTests(unittest.TestCase):
    def test_report_example_units_and_components(self):
        result = calculate_h_water(road_elevation_m=1.35, tide_level_m=1.60,
                                   rainfall_mm=70, drainage_capacity_mm_h=20)
        self.assertAlmostEqual(result.tidal_depth_m, .25)
        self.assertAlmostEqual(result.rain_ponding_m, .05)
        self.assertAlmostEqual(result.h_water_m, .30)
        self.assertEqual(result.status, 'UNCALIBRATED')

    def test_rain_is_total_not_intensity_and_capacity_scales_with_time(self):
        result = calculate_h_water(road_elevation_m=2, tide_level_m=1,
                                   rainfall_mm=40, duration_hours=2, drainage_capacity_mm_h=10)
        self.assertAlmostEqual(result.h_water_m, .02)
        dry = calculate_h_water(road_elevation_m=2, tide_level_m=1,
                                rainfall_mm=5, drainage_capacity_mm_h=10)
        self.assertEqual(dry.h_water_m, 0)

    def test_m2_elevation_offset_and_basin_mask(self):
        result = calculate_h_water(road_elevation_m=1.3, tide_level_m=1.4,
                                   tide_to_road_offset_m=.2, rainfall_mm=0)
        self.assertAlmostEqual(result.h_water_m, .3)
        disconnected = calculate_h_water(road_elevation_m=1.3, tide_level_m=None,
                                         basin_connected=False, rainfall_mm=20)
        self.assertAlmostEqual(disconnected.h_water_m, .02)
        self.assertEqual(disconnected.tidal_depth_m, 0)

    def test_missing_is_not_dry_but_negative_elevations_are_valid(self):
        for tide, rain in ((None, 0), (1.4, None), (None, None)):
            result = calculate_h_water(road_elevation_m=1.3, tide_level_m=tide, rainfall_mm=rain)
            self.assertIsNone(result.h_water_m)
            self.assertEqual(result.status, 'NO_DATA')
        result = calculate_h_water(road_elevation_m=-.5, tide_level_m=-.2, rainfall_mm=0)
        self.assertAlmostEqual(result.h_water_m, .3)

    def test_runoff_accumulation_ratio(self):
        # Default ratio 1.0: (70 - 20) * 1 / 1000 = 0.05 m ponding
        res_default = calculate_h_water(road_elevation_m=2.0, tide_level_m=1.0,
                                        rainfall_mm=70, drainage_capacity_mm_h=20)
        self.assertAlmostEqual(res_default.rain_ponding_m, 0.05)
        self.assertAlmostEqual(res_default.h_water_m, 0.05)
        self.assertAlmostEqual(res_default.runoff_accumulation_ratio, 1.0)

        # Catchment ratio 5.0 (roads receiving runoff from surrounding roofs/alleys):
        # (70 - 20) * 5 / 1000 = 0.25 m ponding
        res_scaled = calculate_h_water(road_elevation_m=2.0, tide_level_m=1.0,
                                       rainfall_mm=70, drainage_capacity_mm_h=20,
                                       runoff_accumulation_ratio=5.0)
        self.assertAlmostEqual(res_scaled.rain_ponding_m, 0.25)
        self.assertAlmostEqual(res_scaled.h_water_m, 0.25)
        self.assertAlmostEqual(res_scaled.runoff_accumulation_ratio, 5.0)

        # Invalid ratio rejected
        with self.assertRaises(ValueError):
            calculate_h_water(road_elevation_m=1, tide_level_m=1, rainfall_mm=10, runoff_accumulation_ratio=-1)

    def test_dynamic_drainage_model_three_regimes_and_overrides(self):
        model = {
            "enabled": True,
            "method": "tide_rain_regime",
            "low_tide_capacity_mm_h": 27.5,
            "heavy_rain_threshold_mm_h": 70.0,
            "heavy_rain_saturation_mm_h": 80.0,
            "heavy_rain_capacity_mm_h": 22.5,
            "tide_choke_threshold_m": 1.32,
            "tide_full_block_m": 1.60,
            "high_tide_max_capacity_mm_h": 10.0,
            "high_tide_min_capacity_mm_h": 0.0,
        }
        # Regime 1: Low tide (<= 1.32 m), normal rain -> 27.5 mm/h drains 25 mm/h completely
        r_low = calculate_h_water(
            road_elevation_m=2.5, tide_level_m=1.20, rainfall_mm=25.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_low.drainage_capacity_mm_h, 27.5)
        self.assertAlmostEqual(r_low.rain_ponding_m, 0.0)
        self.assertAlmostEqual(r_low.h_water_m, 0.0)

        # Boundary tide == 1.32 m still stays in low-tide regime (<= 1.32 m)
        c_at_132 = effective_drainage_capacity_mm_h(
            base_drainage_mm_h=27.5, tide_level_m=1.32, rainfall_mm=30.0,
            duration_hours=1.0, drainage_model=model,
        )
        self.assertAlmostEqual(c_at_132, 27.5)

        # Regime 2: Heavy rain exceeding design frequency (> 70-80 mm/h) saturates to 22.5 mm/h
        r_mid = calculate_h_water(
            road_elevation_m=2.5, tide_level_m=1.00, rainfall_mm=75.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_mid.drainage_capacity_mm_h, 25.0)
        r_heavy = calculate_h_water(
            road_elevation_m=2.5, tide_level_m=1.00, rainfall_mm=85.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_heavy.drainage_capacity_mm_h, 22.5)
        self.assertAlmostEqual(r_heavy.rain_ponding_m, (85.0 - 22.5) * 5.0 / 1000.0)

        # Regime 3: High tide (> 1.32 m) chokes drainage linearly from 10.0 down to 0.0 at 1.60 m
        r_choked = calculate_h_water(
            road_elevation_m=3.0, tide_level_m=1.46, rainfall_mm=40.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_choked.drainage_capacity_mm_h, 5.0)
        self.assertAlmostEqual(r_choked.rain_ponding_m, (40.0 - 5.0) * 5.0 / 1000.0)

        r_blocked = calculate_h_water(
            road_elevation_m=3.0, tide_level_m=1.65, rainfall_mm=40.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_blocked.drainage_capacity_mm_h, 0.0)
        self.assertAlmostEqual(r_blocked.rain_ponding_m, 40.0 * 5.0 / 1000.0)

        # Basin-disconnected road is NOT choked by high river tide
        r_disc = calculate_h_water(
            road_elevation_m=3.0, tide_level_m=1.65, rainfall_mm=40.0,
            duration_hours=1.0, drainage_capacity_mm_h=27.5,
            basin_connected=False, runoff_accumulation_ratio=5.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_disc.drainage_capacity_mm_h, 27.5)
        self.assertAlmostEqual(r_disc.rain_ponding_m, (40.0 - 27.5) * 5.0 / 1000.0)

        # Lower per-edge override (clogged drain = 4.0 mm/h) is respected as upper cap
        c_clogged = effective_drainage_capacity_mm_h(
            base_drainage_mm_h=4.0, tide_level_m=1.00, rainfall_mm=40.0,
            duration_hours=1.0, drainage_model=model,
        )
        self.assertAlmostEqual(c_clogged, 4.0)

        # Disabled model falls back to constant base capacity
        c_off = effective_drainage_capacity_mm_h(
            base_drainage_mm_h=27.5, tide_level_m=1.65, rainfall_mm=40.0,
            duration_hours=1.0, drainage_model={**model, "enabled": False},
        )
        self.assertAlmostEqual(c_off, 27.5)

        # Invalid drainage_model configs rejected
        for bad in (
            "not-a-dict",
            {"enabled": "yes"},
            {"enabled": True, "method": "unknown"},
            {"enabled": True, "heavy_rain_threshold_mm_h": 90.0, "heavy_rain_saturation_mm_h": 70.0},
            {"enabled": True, "tide_choke_threshold_m": 1.70, "tide_full_block_m": 1.60},
            {"enabled": True, "high_tide_max_capacity_mm_h": 5.0, "high_tide_min_capacity_mm_h": 10.0},
            {"enabled": True, "tide_choke_full_freeboard_m": 0.5},
            {"enabled": True, "tide_choke_full_freeboard_m": 1.5, "tide_choke_max_freeboard_m": 0.5},
            {"enabled": True, "tide_choke_max_freeboard_m": True},
            {"enabled": True, "tide_choke_max_freeboard_m": float("nan")},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_drainage_model(bad)

    def test_elevation_freeboard_attenuates_tidal_choking(self):
        model = {
            "enabled": True,
            "method": "tide_rain_regime",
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
        }
        # Tide 1.65 m + 0.89 m offset = 2.54 m local water level (BĐ III full block).
        # 1) Low-lying road (elev = 2.40 m -> freeboard = -0.14 m <= 0.5 m): 100% choked (0.0 mm/h)
        r_low = calculate_h_water(
            road_elevation_m=2.40, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            rainfall_mm=40.0, duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=2.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_low.drainage_capacity_mm_h, 0.0)
        self.assertAlmostEqual(r_low.tidal_depth_m, 0.14)
        self.assertAlmostEqual(r_low.rain_ponding_m, 40.0 * 2.0 / 1000.0)

        # 2) Mid-elevation road (elev = 3.54 m -> freeboard = 1.00 m, midpoint of 0.5..1.5 m):
        #    50% choke weight -> 0.5 * 27.5 + 0.5 * 0.0 = 13.75 mm/h
        r_mid = calculate_h_water(
            road_elevation_m=3.54, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            rainfall_mm=40.0, duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=2.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_mid.drainage_capacity_mm_h, 13.75)
        self.assertAlmostEqual(r_mid.tidal_depth_m, 0.0)
        self.assertAlmostEqual(r_mid.rain_ponding_m, (40.0 - 13.75) * 2.0 / 1000.0)

        # 3) High road (elev = 5.00 m -> freeboard = 2.46 m >= 1.5 m):
        #    unobstructed by river tide (27.5 mm/h under normal rain, 22.5 mm/h under 85 mm/h rain)
        r_high = calculate_h_water(
            road_elevation_m=5.00, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            rainfall_mm=40.0, duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=2.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_high.drainage_capacity_mm_h, 27.5)
        self.assertAlmostEqual(r_high.rain_ponding_m, (40.0 - 27.5) * 2.0 / 1000.0)

        r_high_heavy = calculate_h_water(
            road_elevation_m=5.00, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            rainfall_mm=85.0, duration_hours=1.0, drainage_capacity_mm_h=27.5,
            runoff_accumulation_ratio=2.0, drainage_model=model,
        )
        self.assertAlmostEqual(r_high_heavy.drainage_capacity_mm_h, 22.5)

        # 4) Step boundary when max_freeboard == full_freeboard
        step_model = {**model, "tide_choke_full_freeboard_m": 1.0, "tide_choke_max_freeboard_m": 1.0}
        c_step_choked = effective_drainage_capacity_mm_h(
            base_drainage_mm_h=27.5, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            road_elevation_m=3.54, rainfall_mm=40.0, duration_hours=1.0, drainage_model=step_model,
        )
        c_step_free = effective_drainage_capacity_mm_h(
            base_drainage_mm_h=27.5, tide_level_m=1.65, tide_to_road_offset_m=0.89,
            road_elevation_m=3.55, rainfall_mm=40.0, duration_hours=1.0, drainage_model=step_model,
        )
        self.assertAlmostEqual(c_step_choked, 0.0)
        self.assertAlmostEqual(c_step_free, 27.5)

    def test_invalid_numbers_rejected(self):
        base = dict(road_elevation_m=1, tide_level_m=1.5, rainfall_mm=10)
        for key, value in [('road_elevation_m', float('nan')), ('tide_level_m', float('inf')),
                           ('rainfall_mm', -1), ('drainage_capacity_mm_h', -1),
                           ('duration_hours', 0), ('basin_connected', 1), ('rainfall_mm', True)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                calculate_h_water(**dict(base, **{key: value}))


class HistoryEstimationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.rain_path, self.tide_path = self.directory / 'hourly.csv', self.directory / 'phu_an.csv'
        self.begin = datetime(2026, 2, 21, tzinfo=timezone.utc)
        self.rain_rows = [dict(time_utc=(self.begin + timedelta(hours=h)).isoformat(), precipitation_mm=2)
                          for h in range(24)]
        self.events = [dict(station='Phu An', kind='observed', event_type=kind, water_level_m=level,
                            time_utc=(self.begin + timedelta(hours=h)).isoformat(), value_status='available',
                            issued_at='2026-02-22T08:00:00+07:00', source_url='https://kttvnb.vn/example.pdf')
                       for h, kind, level in [(0, 'high', 1.), (6, 'low', -.2), (12, 'high', 1.8), (18, 'low', -.3)]]
        self.write_files()

    def write_files(self):
        with self.rain_path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['time_utc', 'precipitation_mm'])
            writer.writeheader()
            writer.writerows(self.rain_rows)
        export_csv(self.tide_path, self.events)

    def estimator(self):
        return HistoricalWaterEstimator(self.rain_path, self.tide_path)

    def test_exact_point_and_linear_interpolation_and_timezone(self):
        estimator = self.estimator()
        exact = estimator.estimate(at='2026-02-21T07:00:00+07:00', road_elevation_m=.5)
        self.assertAlmostEqual(exact['h_water_m'], .502)
        self.assertEqual(exact['tide_input']['method'], 'observed_extremum')
        interpolated = estimator.estimate(at='2026-02-21T10:00:00+07:00', road_elevation_m=.1)
        self.assertAlmostEqual(interpolated['h_water_m'], .302)
        self.assertEqual(interpolated['tide_input']['method'], 'linear_between_extrema')
        self.assertEqual(interpolated['mode'], 'historical_reconstruction')
        self.assertEqual(len(interpolated['tide_input']['points']), 2)

    def test_no_extrapolation_large_gaps_or_disabled_interpolation(self):
        estimator = self.estimator()
        for at, options, reason in [
            ('2026-02-21T23:00:00+00:00', {}, 'TIDE_NOT_BRACKETED'),
            ('2026-02-21T03:00:00+00:00', {'max_tide_gap_hours': 4}, 'TIDE_GAP_TOO_LARGE'),
            ('2026-02-21T03:00:00+00:00', {'interpolate_tide': False}, 'NO_EXACT_TIDE_OBSERVATION')]:
            with self.subTest(reason=reason):
                result = estimator.estimate(at=at, road_elevation_m=.5, **options)
                self.assertIsNone(result['h_water_m'])
                self.assertEqual(result['tide_input']['reason'], reason)

    def test_non_alternating_extrema_are_not_interpolated(self):
        self.events[1]['event_type'] = 'high'
        self.write_files()
        result = self.estimator().estimate(at='2026-02-21T03:00:00+00:00', road_elevation_m=.5)
        self.assertEqual(result['tide_input']['reason'], 'NON_ALTERNATING_EXTREMA')

    def test_rain_window_partial_hour_and_missing_coverage(self):
        estimator = self.estimator()
        result = estimator.estimate(at='2026-02-21T03:30:00+00:00', road_elevation_m=5,
                                     rain_window_hours=2.5)
        self.assertAlmostEqual(result['rainfall_mm'], 5)
        self.assertEqual(result['rain_method'], 'uniform_within_hour')
        self.assertAlmostEqual(result['h_water_m'], .005)
        early = estimator.estimate(at='2026-02-21T00:00:00+00:00', road_elevation_m=5,
                                    rain_window_hours=3)
        self.assertEqual(early['status'], 'NO_DATA')
        self.rain_rows[3]['precipitation_mm'] = ''
        self.write_files()
        missing = self.estimator().estimate(at='2026-02-21T03:00:00+00:00', road_elevation_m=5)
        self.assertIsNone(missing['h_water_m'])
        self.assertIn('MISSING_RAIN', missing['reason_codes'])

    def test_rain_gap_and_overlap_not_silently_used(self):
        self.rain_rows.pop(3)
        self.write_files()
        result = self.estimator().estimate(at='2026-02-21T03:00:00+00:00', road_elevation_m=5)
        self.assertIsNone(result['h_water_m'])
        self.rain_rows.append(dict(time_utc='2026-02-21T01:30:00+00:00', precipitation_mm=2))
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            self.estimator()

    def test_no_tide_needed_for_disconnected_road_and_no_naive_datetime(self):
        estimator = self.estimator()
        result = estimator.estimate(at='2026-02-21T23:00:00+00:00', road_elevation_m=5, basin_connected=False)
        self.assertAlmostEqual(result['h_water_m'], .002)
        self.assertEqual(result['tide_input']['method'], 'not_required')
        with self.assertRaisesRegex(ValueError, 'timezone'):
            estimator.estimate(at='2026-02-21T12:00:00', road_elevation_m=5)

    def test_forecast_csv_cannot_enter_historical_reconstruction(self):
        self.events[0]['kind'] = 'forecast'
        self.write_files()
        with self.assertRaisesRegex(ValueError, 'not forecasts'):
            self.estimator()


if __name__ == '__main__':
    unittest.main()
