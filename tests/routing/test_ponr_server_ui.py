"""Integration checks for Week 9 M3/M12 cross-platform mobile telemetry connected onto Week 10 main."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
DEMO_HTML = ROOT / "smartroute_demo.html"
GPS_NAV_JS = ROOT / "web" / "static" / "js" / "gps_nav.js"


class TestConnectedMobileTelemetryAndPNR(unittest.TestCase):
    def test_generated_demo_html_preserves_main_and_wires_ios_voice_and_pnr(self) -> None:
        html = DEMO_HTML.read_text(encoding="utf-8")
        self.assertNotIn("\ufffd", html)

        # Preserve Week 10 main baseline invariants (GPS-default, 1km flood cache, provenance, DEMO LAB)
        for main_token in (
            "const GPS_FLOOD_REFRESH_METERS = 1000;",
            "const FLOOD_CACHE_KEY = 'smartroute_demo_flood_cache_v1';",
            "id=\"routeProvenanceBadge\"",
            "id=\"degradedNotice\"",
            "id=\"demoControlPill\"",
            "/api/safety_buffer",
        ):
            self.assertIn(main_token, html, f"Lost origin/main invariant: {main_token}")

        # Verify connected M3/M12 mobile telemetry, Safari iOS unlock, vi-VN voice, and offline PNR escape
        for toan_token in (
            "unlockMobileAudioAndSpeech",
            "selectVietnameseVoice",
            "iosVisualFlashOverlay",
            "triggerPlatformFeedback",
            "findBrowserEscapeJunction",
        ):
            self.assertIn(toan_token, html, f"Missing connected M3/M12 token: {toan_token}")

        # Verify the hardcoded '50 mét' TTS bug is fixed in triggerHapticAndVoiceAlert
        self.assertNotIn("Phía trước 50 mét có đoạn", html)

        # Run the shipped HTML script in Node VM mocking iPhone Safari without stubbing localStorage
        node_probe = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('smartroute_demo.html', 'utf8');
global.window = {};
Object.defineProperty(globalThis, 'navigator', {
  value: { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)', platform: 'iPhone', maxTouchPoints: 5 },
  configurable: true,
});
global.document = { addEventListener: () => {} };
vm.runInThisContext(html.split('<script>').pop().split('</script>')[0]);
if (detectMobilePlatform() !== 'ios') process.exit(3);
const route = browserRoutes({lat: 10.8012, lon: 106.7112}, {lat: 10.8035, lon: 106.7160}, 'SCOOTER_AUTO', 20, 17.5, 10, []);
if (!route || !route.edgeIds || route.edgeIds.length < 3) process.exit(2);
const midIdx = Math.min(route.coords.length - 1, Math.floor(route.coords.length * 0.6));
const threatPt = route.coords[midIdx];
const pnr = findBrowserEscapeJunction(route.edgeIds, 0, 'SCOOTER_AUTO', 20, threatPt[0], threatPt[1], 38, 6.0, 8.33);
console.log(JSON.stringify(pnr));
"""
        proc = subprocess.run(
            ["node", "-e", node_probe],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"node failed: {proc.stderr}")
        pnr = json.loads(proc.stdout.strip())
        self.assertTrue(pnr["triggered"])
        self.assertTrue(pnr["point_of_no_return"])
        self.assertEqual(len(pnr["decision_coord"]), 2)
        self.assertGreater(pnr["dh_dt_cm_per_min"], 0)
        self.assertIn("safety_buffer_s", pnr)

    def test_fastapi_gps_nav_js_supports_ios_flash_beep_and_vi_voice(self) -> None:
        js = GPS_NAV_JS.read_text(encoding="utf-8")
        for token in (
            "selectVietnameseVoice",
            "unlockAudioAndSpeech",
            "triggerIosVisualFlash",
            "playAlertBeep",
            "detectPlatform",
        ):
            self.assertIn(token, js, f"Missing FastAPI gps_nav.js telemetry helper: {token}")

        # Verify valid JS syntax using Node
        proc = subprocess.run(
            ["node", "--check", str(GPS_NAV_JS)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"gps_nav.js syntax check failed: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
