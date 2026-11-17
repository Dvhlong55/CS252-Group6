"""Unit tests for Webster 3-Intersection Lookup & Voice Alert Generator (Week 08 Deliverables).

Owner: Tran Duc Toan (25125091) - Group 06
Verifies:
- Webster lookup table for Hang Xanh (45s), D2-D5 (30s), Dinh Bo Linh (40s)
- ETA breakdown calculation (Driving time + Webster delay)
- Vietnamese Web Speech API voice synthesis script generator
"""

import unittest

from smartroute.signals import (
    MAJOR_INTERSECTIONS_WEBSTER_LOOKUP,
    format_eta_breakdown,
    get_all_major_intersections,
    get_major_intersection_delay,
)
from smartroute.alerts import (
    POTHOLE_VOICE_ALERT_VI,
    generate_web_speech_script,
    get_pothole_voice_text,
)


class TestWebsterIntersectionLookup(unittest.TestCase):
    """Verify lookup delays for major Binh Thanh intersections required in Week 08."""

    def test_three_major_intersections_exist(self):
        lookup = get_all_major_intersections()
        self.assertIn("hang_xanh", lookup)
        self.assertIn("d2_d5", lookup)
        self.assertIn("dinh_bo_linh", lookup)

    def test_exact_delay_values(self):
        # Hang Xanh: 45s (Task Division 2 requirement)
        self.assertEqual(get_major_intersection_delay("hang_xanh"), 45.0)
        # D2 - D5: 30s
        self.assertEqual(get_major_intersection_delay("d2_d5"), 30.0)
        # Dinh Bo Linh: 40s
        self.assertEqual(get_major_intersection_delay("dinh_bo_linh"), 40.0)

    def test_fuzzy_name_matching(self):
        # Case insensitive and human name matching
        self.assertEqual(get_major_intersection_delay("Ngã tư Hàng Xanh"), 45.0)
        self.assertEqual(get_major_intersection_delay("HANG_XANH"), 45.0)
        self.assertEqual(get_major_intersection_delay("D2-D5"), 30.0)
        self.assertEqual(get_major_intersection_delay("Giao lộ D2 – D5"), 30.0)
        self.assertEqual(get_major_intersection_delay("Đinh Bộ Lĩnh"), 40.0)

    def test_unknown_intersection_raises_key_error(self):
        with self.assertRaises(KeyError):
            get_major_intersection_delay("non_existent_junction_123")


class TestETABreakdown(unittest.TestCase):
    """Verify time decomposition: ETA = Driving time + Webster intersection delay."""

    def test_single_intersection_breakdown(self):
        # 180s driving + 45s Hang Xanh = 225s total
        res = format_eta_breakdown(driving_time_s=180.0, intersections=["hang_xanh"])
        self.assertEqual(res["driving_time_s"], 180.0)
        self.assertEqual(res["total_signal_delay_s"], 45.0)
        self.assertEqual(res["total_eta_s"], 225.0)
        self.assertIn("3 phút lăn bánh", res["breakdown_text"])
        self.assertIn("45s chờ đèn", res["breakdown_text"])
        self.assertIn("Ngã tư Hàng Xanh", res["breakdown_text"])

    def test_multi_intersection_breakdown(self):
        # 300s driving + 45s (Hang Xanh) + 30s (D2-D5) = 375s total
        res = format_eta_breakdown(
            driving_time_s=300.0, intersections=["hang_xanh", "d2_d5"]
        )
        self.assertEqual(res["total_signal_delay_s"], 75.0)
        self.assertEqual(res["total_eta_s"], 375.0)
        self.assertIn("75s chờ đèn", res["breakdown_text"])

    def test_no_intersections(self):
        res = format_eta_breakdown(driving_time_s=120.0, intersections=[])
        self.assertEqual(res["total_signal_delay_s"], 0.0)
        self.assertEqual(res["total_eta_s"], 120.0)


class TestVoiceAlertPrompt(unittest.TestCase):
    """Verify Vietnamese Web Speech API prompt generation for Simulate Drive."""

    def test_exact_prompt_wording(self):
        expected = "Chú ý: Phía trước 50 mét có ổ gà ngập nước, vui lòng giảm tốc độ"
        self.assertEqual(POTHOLE_VOICE_ALERT_VI, expected)
        self.assertEqual(get_pothole_voice_text(50, "ổ gà ngập nước"), expected)

    def test_web_speech_script_generation(self):
        js_code = generate_web_speech_script()
        self.assertIn("playPotholeVoiceAlert", js_code)
        self.assertIn("speechSynthesis", js_code)
        self.assertIn("SpeechSynthesisUtterance", js_code)
        self.assertIn("vi-VN", js_code)
        self.assertIn(POTHOLE_VOICE_ALERT_VI, js_code)


if __name__ == "__main__":
    unittest.main()
