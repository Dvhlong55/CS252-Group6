"""Unit tests for Week 09 Point of No Return Alerts & Cross-Platform Mobile Telemetry.

Owner: Tran Duc Toan (25125091) - Group 06
Verifies:
- Point of No Return (PNR) trap detection when entry H <= H_safe yet rising dH/dt
  causes depth to exceed H_safe before finishing segment traversal (Safety Buffer <= 0)
- Last-safe upstream escape junction identification (excluding threatened edges & U-turns)
- Integration bridge accepting M5 RouteSafetyAssessment objects from Tien Dung
- Cross-platform mobile alert adaptation (Android vibrate vs iOS visual_flash + beep)
- Web Speech API vi-VN selector & synchronous iOS Safari audio unlock script generation
"""

from types import SimpleNamespace
import unittest

import networkx as nx

from smartroute.alerts import (
    AlertLevel,
    AlertModality,
    PointOfNoReturnAlert,
    alert_from_safety_assessment,
    estimate_rain_rising_rate_mps,
    evaluate_point_of_no_return,
    generate_ios_audio_unlock_script,
    generate_mobile_telemetry_script,
    generate_web_speech_script,
    get_point_of_no_return_voice_text,
    resolve_platform_modalities,
)
from smartroute.routing.types import Vehicle


class TestCrossPlatformMobileTelemetry(unittest.TestCase):
    """Verify Android vs Safari iOS modality fallbacks and JS unlock helpers."""

    def test_android_keeps_vibration(self):
        mods = (AlertModality.POPUP, AlertModality.SOUND, AlertModality.VIBRATION, AlertModality.SPEECH)
        self.assertEqual(resolve_platform_modalities(mods, platform="android"), mods)

    def test_ios_replaces_vibration_with_visual_flash_and_beep(self):
        mods = (AlertModality.POPUP, AlertModality.VIBRATION, AlertModality.SPEECH)
        adapted = resolve_platform_modalities(mods, platform="ios")
        self.assertNotIn(AlertModality.VIBRATION, adapted)
        self.assertIn(AlertModality.VISUAL_FLASH, adapted)
        self.assertIn(AlertModality.SOUND, adapted)
        self.assertIn(AlertModality.SPEECH, adapted)

    def test_ios_audio_unlock_script_contains_sync_resume_and_speech_primer(self):
        js = generate_ios_audio_unlock_script()
        self.assertIn("unlockMobileAudioAndSpeech", js)
        self.assertIn("AudioContext", js)
        self.assertIn("webkitAudioContext", js)
        self.assertIn(".resume()", js)
        self.assertIn("SpeechSynthesisUtterance", js)

    def test_mobile_telemetry_script_wires_vi_voice_and_platform_branch(self):
        js = generate_mobile_telemetry_script()
        self.assertIn("selectVietnameseVoice", js)
        self.assertIn("vi-VN", js)
        self.assertIn("detectMobilePlatform", js)
        self.assertIn("ios-flash-critical", js)
        self.assertIn("navigator.vibrate", js)


class TestPointOfNoReturnEngine(unittest.TestCase):
    """Verify rising-water PNR detection & last-safe escape junction finding."""

    def setUp(self):
        # Build small Binh Thanh street graph:
        # 1 (Hang Xanh) --[300m, safe]--> 2 (Escape Junction) --[300m, rising flood]--> 3 (Low Basin)
        #                                        \--[250m, dry turnoff 'Dien Bien Phu']--> 4 (Safe)
        self.graph = nx.MultiDiGraph()
        self.graph.add_node(1, y=10.8016, x=106.7115)
        self.graph.add_node(2, y=10.8038, x=106.7130)
        self.graph.add_node(3, y=10.8060, x=106.7155)
        self.graph.add_node(4, y=10.8020, x=106.7165)

        self.graph.add_edge(1, 2, key=0, length=300.0, name="Xô Viết Nghệ Tĩnh")
        self.graph.add_edge(2, 1, key=0, length=300.0, name="Xô Viết Nghệ Tĩnh")
        self.graph.add_edge(2, 3, key=0, length=400.0, name="Ung Văn Khiêm")
        self.graph.add_edge(2, 4, key=0, length=250.0, name="Điện Biên Phủ")

        self.edges = [(1, 2, 0), (2, 3, 0)]

    def test_pnr_trap_detected_and_picks_non_uturn_escape_junction(self):
        # Speed = 10 m/s -> hits node 2 at 30s, crosses edge (2,3) in 40s (total 70s).
        # Edge (2,3) starts at 14cm (< 20cm scooter H_safe), rising at 0.2 cm/s (12 cm/min):
        # At entry (30s): H = 14 + 0.2*30 = 20.0cm? Let's use H0 = 15cm, rate = 0.001 m/s (6 cm/min):
        # Entry at t=30s -> 18.0cm (<= 20cm, enters legally!), t_unsafe = (0.20 - 0.18)/0.001 = 20s < cross_s (40s)!
        # So safety_buffer = 20 - 40 = -20s <= 0 => CRITICAL Point of No Return!
        alert = evaluate_point_of_no_return(
            current_coord=(10.8016, 106.7115),
            upcoming_edges=self.edges,
            vehicle_or_h_safe=Vehicle.SCOOTER_AUTO,  # H_safe = 0.20m
            edge_depths_m={"2:3:0": 0.15},
            edge_rates_mps={"2:3:0": 0.001, "1:2:0": 0.0, "2:4:0": 0.0},
            speed_mps=10.0,
            graph=self.graph,
        )
        self.assertIsInstance(alert, PointOfNoReturnAlert)
        self.assertTrue(alert.triggered)
        self.assertTrue(alert.point_of_no_return)
        self.assertEqual(alert.threat_status, "CRITICAL")
        self.assertEqual(alert.level, AlertLevel.CRITICAL)
        self.assertEqual(alert.decision_node_id, 2)
        self.assertEqual(alert.escape_edge_ids, ("2:4:0",))
        self.assertEqual(alert.escape_street_name, "Điện Biên Phủ")
        self.assertAlmostEqual(alert.safety_buffer_s, -20.0, places=2)
        self.assertIn("POINT OF NO RETURN", alert.message_vi)
        self.assertIn("Điện Biên Phủ", alert.voice_prompt_vi)

        # Verify to_payload and to_dict compatibility
        payload = alert.to_payload()
        self.assertEqual(payload.hazard_type, "POINT_OF_NO_RETURN")
        ios_dict = alert.to_dict(platform="ios")
        self.assertNotIn("vibration", ios_dict["modalities"])
        self.assertIn("visual_flash", ios_dict["modalities"])

    def test_warning_when_safety_buffer_positive_but_narrow(self):
        # Edge (2,3) H0 = 0.10m, rate = 0.0005 m/s (3 cm/min).
        # At entry t=30s -> 0.115m. t_unsafe = (0.20 - 0.115)/0.0005 = 170s.
        # cross_s = 40s -> safety_buffer = 130s (0 < 130 <= 300) => WARNING, PNR=False.
        alert = evaluate_point_of_no_return(
            current_coord=(10.8016, 106.7115),
            upcoming_edges=self.edges,
            vehicle_or_h_safe=0.20,
            edge_depths_m={"2:3:0": 0.10},
            edge_rates_mps={"2:3:0": 0.0005},
            speed_mps=10.0,
            warning_buffer_s=300.0,
            graph=self.graph,
        )
        self.assertTrue(alert.triggered)
        self.assertFalse(alert.point_of_no_return)
        self.assertEqual(alert.threat_status, "WARNING")
        self.assertEqual(alert.level, AlertLevel.WARNING)
        self.assertAlmostEqual(alert.safety_buffer_s, 130.0, places=1)

    def test_bridge_from_m5_route_safety_assessment(self):
        fake_threat = SimpleNamespace(
            current_depth_m=0.19,
            depth_at_exit_m=0.23,
            dh_dt_mps=0.001,
            dh_dt_cm_per_min=6.0,
            trend="RISING",
            time_to_unsafe_s=10.0,
            safety_buffer_s=-30.0,
        )
        fake_assessment = SimpleNamespace(
            alert_level="CRITICAL",
            point_of_no_return=True,
            reroute_suggested=True,
            threat_status="CRITICAL",
            first_threat=fake_threat,
            first_threat_edge_id="2:3:0",
            distance_to_threat_m=300.0,
            time_to_threat_s=30.0,
            decision_node_id=2,
            distance_to_decision_node_m=295.0,
            decision_window_s=29.5,
            escape_edge_ids=("2:4:0",),
            min_safety_buffer_s=-30.0,
            max_dh_dt_mps=0.001,
            message_vi="NGUY HIỂM (POINT OF NO RETURN): Rẽ thoát hiểm ngay!",
            model_status="SCENARIO",
        )
        # Mock forecaster delegating via evaluate_route_safety
        class MockForecaster:
            def evaluate_route_safety(self, *args, **kwargs):
                return fake_assessment

        alert = evaluate_point_of_no_return(
            current_coord=(10.8016, 106.7115),
            upcoming_edges=self.edges,
            vehicle_or_h_safe=Vehicle.SCOOTER_AUTO,
            forecaster=MockForecaster(),
            graph=self.graph,
        )
        self.assertTrue(alert.point_of_no_return)
        self.assertEqual(alert.model_status, "SCENARIO")
        self.assertEqual(alert.escape_street_name, "Điện Biên Phủ")
        self.assertAlmostEqual(alert.dh_dt_cm_per_min, 6.0, places=2)
        self.assertIsNotNone(alert.decision_coord)

    def test_flash_rain_rising_rate_estimator(self):
        rate_dry = estimate_rain_rising_rate_mps(10.0)
        rate_surge = estimate_rain_rising_rate_mps(78.0)  # net 60 mm/h heavy tropical storm
        self.assertEqual(rate_dry, 0.0)
        self.assertGreater(rate_surge, 0.0)

    def test_safe_route_returns_non_triggered(self):
        alert = evaluate_point_of_no_return(
            current_coord=(10.8016, 106.7115),
            upcoming_edges=self.edges,
            vehicle_or_h_safe=Vehicle.SUV,  # 50cm
            edge_depths_m={"2:3:0": 0.15},
            edge_rates_mps=0.0,
            graph=self.graph,
        )
        self.assertFalse(alert.triggered)
        self.assertFalse(alert.point_of_no_return)
        self.assertEqual(alert.threat_status, "SAFE")


if __name__ == "__main__":
    unittest.main()
