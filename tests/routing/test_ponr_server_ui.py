"""End-to-end integration checks for Week 9 PNR API, browser graph escape helper, and mobile UI."""

from __future__ import annotations

import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import subprocess
import threading
import unittest
from urllib.request import Request, urlopen

import server as smartroute_server


ROOT = Path(__file__).resolve().parents[2]
DEMO_HTML = ROOT / "smartroute_demo.html"


class TestPointOfNoReturnServerAndUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), smartroute_server.SmartRouteHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_get_ponr_ios_adapts_modalities_on_critical_surge(self) -> None:
        url = (
            f"http://127.0.0.1:{self.port}/api/point_of_no_return"
            "?lat=10.8020&lon=106.7115&rain_mm_h=240&base_depth_cm=19.5&veh=SCOOTER_AUTO&platform=ios"
        )
        with urlopen(url, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))

        self.assertTrue(data["triggered"])
        self.assertTrue(data["point_of_no_return"])
        self.assertIn(data["threat_status"], {"CRITICAL", "UNSAFE_NOW"})
        self.assertIn("visual_flash", data["modalities"])
        self.assertIn("sound", data["modalities"])
        self.assertIn("speech", data["modalities"])
        self.assertNotIn("vibration", data["modalities"])
        self.assertTrue(data["message_vi"])
        self.assertTrue(data["voice_prompt_vi"])
        self.assertIsNotNone(data["decision_coord"])

    def test_post_ponr_android_uses_vibration_and_explicit_rate(self) -> None:
        payload = json.dumps({
            "lat": 10.8020,
            "lon": 106.7115,
            "dh_dt_cm_per_min": 8.0,
            "base_depth_cm": 16.5,
            "h_safe_cm": 20.0,
            "speed_mps": 8.33,
            "platform": "android",
            "edges": ["101:102:0", "102:103:0"],
            "edge_lengths_m": [80.0, 260.0],
        }).encode("utf-8")
        req = Request(
            f"http://127.0.0.1:{self.port}/api/point_of_no_return",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))

        self.assertTrue(data["triggered"])
        self.assertTrue(data["point_of_no_return"])
        self.assertEqual(data["threat_status"], "CRITICAL")
        self.assertGreaterEqual(data["dh_dt_cm_per_min"], 8.0)
        self.assertIn("vibration", data["modalities"])
        self.assertNotIn("visual_flash", data["modalities"])
        self.assertEqual(data["platform"], "android")

    def test_api_route_exposes_edges_list_when_router_active(self) -> None:
        url = f"http://127.0.0.1:{self.port}/api/route?orig=hang_xanh&dest=ftu2&veh=SCOOTER_AUTO&time=17:30"
        with urlopen(url, timeout=8) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
        if smartroute_server.ROUTER_AVAILABLE and data.get("status") == "OK":
            self.assertIsInstance(data.get("edges"), list)
            self.assertGreater(len(data["edges"]), 0)

    def test_generated_demo_html_mobile_telemetry_and_browser_escape(self) -> None:
        html = DEMO_HTML.read_text(encoding="utf-8")
        self.assertNotIn("\ufffd", html)
        for token in (
            "navigator.geolocation.watchPosition",
            "unlockMobileAudioAndSpeech",
            "selectVietnameseVoice",
            "iosVisualFlashOverlay",
            "btnLiveGpsToggle",
            "/api/point_of_no_return",
            "findBrowserEscapeJunction",
            "Bắt đầu dẫn đường",
            "Start Navigation",
            "etaWebsterBreakdown",
        ):
            self.assertIn(token, html, f"Missing expected mobile telemetry token: {token}")

        # Execute the exact shipped script in Node VM (matching browser_graph_probe.cjs)
        node_probe = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('smartroute_demo.html', 'utf8');
global.window = {};
global.localStorage = { getItem: () => null, setItem: () => {} };
Object.defineProperty(globalThis, 'navigator', {
  value: { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)', platform: 'iPhone', maxTouchPoints: 5 },
  configurable: true,
});
global.document = {};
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


if __name__ == "__main__":
    unittest.main()
