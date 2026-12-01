# Protected invariants

Tested tree `a595f2899b5b388cee30a5e20bf43e345d37c79f`. Original Step 1 PRE `31fa20db57690b8fa54b64f0100085f5692bfe0a`. Updated upstream `873e7f4b4810baac52fdca77c14d8daaae9a70bd`.

The user requested the published GPS/QĐ11 update during the rerun. P6 checks the original PRE before that integration and compares all six upstream files byte-for-byte to the updated upstream afterward. The builder was never executed.

| ID | Invariant | Result | Evidence |
| --- | --- | --- | --- |
| P1 | Clearance equality in routing and the server | PASS | 153 passed, 6 skipped, 920 deselected in 7.56s · 1 passed in 5.40s |
| P2 | QĐ5 alpha time–risk objective | PASS | 9 passed in 1.57s |
| P3 | QĐ18 two-leg hub transfer | PASS | 3 passed in 1.56s |
| P4 | Official reports with the development key unset | PASS | 4 passed, 7 deselected in 4.98s |
| P5 | Distinct reporters, RSS sources, depth units and Noisy-OR | PASS | 9 passed in 3.32s · 6 passed in 0.18s |
| P6 | Generated UI and builder match the approved upstream | PASS | 3 passed in 4.07s |
| P7 | Web services and report-conformance tests | PASS | 46 passed in 5.77s |
| P8 | Golden route records | PASS | 1 passed in 1.65s |

## P1 — Clearance equality in routing and the server

```text
$ grep -nE 'H_safe|h_safe' src/smartroute/routing/*.py
src/smartroute/routing/adapters.py:53:        if any(clearance[v.value] != v.h_safe for v in Vehicle):
src/smartroute/routing/api.py:370:                    limit = min(clearance_m or vehicle.h_safe, CONFIG["flood"]["universal_limit_m"])
src/smartroute/routing/config.py:16:        "SCOOTER_AUTO": {"h_safe_m": 0.20, "car_like": False, "speed_factor": 1.0},
src/smartroute/routing/config.py:17:        "SEDAN": {"h_safe_m": 0.25, "car_like": True, "speed_factor": 1.0},
src/smartroute/routing/config.py:18:        "MOTORBIKE_MANUAL": {"h_safe_m": 0.30, "car_like": False, "speed_factor": 1.0},
src/smartroute/routing/config.py:19:        "SUV": {"h_safe_m": 0.50, "car_like": True, "speed_factor": 1.0},
src/smartroute/routing/costs.py:56:def water_drag_factor(depth_m: float, h_safe_m: float) -> float:
src/smartroute/routing/costs.py:57:    """Dimensionless resistance. Depth at or above clearance (QĐ2: H >= H_safe) is impassable."""
src/smartroute/routing/costs.py:61:        or depth_m >= min(h_safe_m, _FLOOD_LIMIT)
src/smartroute/routing/costs.py:70:        / (h_safe_m - _FLOOD_THRESHOLD)
src/smartroute/routing/costs.py:74:def flood_cost(base_s: float, depth_m: float, h_safe_m: float) -> float:
src/smartroute/routing/costs.py:76:    drag = water_drag_factor(depth_m, h_safe_m)
src/smartroute/routing/costs.py:254:                drag = water_drag_factor(state.depth_m, self.clearance_m or vehicle.h_safe)
src/smartroute/routing/costs.py:300:def risk_penalty_s(length_m: float, speed_mps: float, depth_m: float, h_safe_m: float) -> float:
src/smartroute/routing/costs.py:301:    """QĐ5 RiskPenalty in seconds: 0 when dry (< threshold), linear up to H_safe.
src/smartroute/routing/costs.py:303:    RiskPenalty = (length / V_base) * 4.0 * (H - 0.05) / (H_safe - 0.05). It is a
src/smartroute/routing/costs.py:305:    Φwater. Only defined for passable depths; H >= H_safe is the +inf gate.
src/smartroute/routing/costs.py:309:    ratio = (depth_m - _FLOOD_THRESHOLD) / (h_safe_m - _FLOOD_THRESHOLD)
src/smartroute/routing/costs.py:353:                float(data["length"]), speed, state.depth_m, self.clearance_m or vehicle.h_safe
src/smartroute/routing/multimodal.py:5:vehicle, H_safe 0.50 m by default). Hub coordinates reuse the verified pilot
src/smartroute/routing/temporal.py:80:        """clearance_m: optional vehicle clearance in metres (overrides H_safe)."""
src/smartroute/routing/types.py:36:    def h_safe(self) -> float:
src/smartroute/routing/types.py:38:        return float(CONFIG["vehicles"][self.value]["h_safe_m"])
src/smartroute/routing/verify.py:29:    clearance = getattr(cost_fn, "clearance_m", None) or vehicle.h_safe
[exit 0]
```

```text
$ rg -n 'depth >= clearance|reported_depth >= clearance|depth_m >= min|or depth >= limit' server.py src/smartroute/routing/{costs,verify}.py
src/smartroute/routing/costs.py:61:        or depth_m >= min(h_safe_m, _FLOOD_LIMIT)
src/smartroute/routing/verify.py:40:        or depth >= limit
server.py:1679:        blocked_points = [point for point, depth in floods.items() if depth >= clearance]
server.py:1737:                if reported_depth >= clearance:
server.py:1793:                    rerouted = dry_depth >= clearance
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q -k 'H_safe or F0001 or clearance'
........................................................................ [ 45%]
.....................................................................sss [ 90%]
.....sss.......                                                          [100%]
153 passed, 6 skipped, 920 deselected in 7.56s
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/test_suite/test_verified_flood_routing.py::test_custom_thresholds_and_complete_flood_snapshot
.                                                                        [100%]
1 passed in 5.40s
[exit 0]
```


## P2 — QĐ5 alpha time–risk objective

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- src/smartroute/routing/costs.py src/smartroute/routing/config.py src/smartroute/routing/routing_config.yaml
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/routing/test_alpha_objective.py
.........                                                                [100%]
9 passed in 1.57s
[exit 0]
```


## P3 — QĐ18 two-leg hub transfer

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- src/smartroute/routing/multimodal.py src/smartroute/routing/api.py
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/routing/test_multimodal.py
...                                                                      [100%]
3 passed in 1.56s
[exit 0]
```


## P4 — Official reports with the development key unset

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- server.py
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/test_suite/test_audit_server_ui_fixes.py -k n01
....                                                                     [100%]
4 passed, 7 deselected in 4.98s
[exit 0]
```


## P5 — Distinct reporters, RSS sources, depth units and Noisy-OR

```text
$ git diff 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- src/smartroute/crowd_consensus/filter.py
diff --git a/src/smartroute/crowd_consensus/filter.py b/src/smartroute/crowd_consensus/filter.py
index 84d50f6..3c7bf79 100644
--- a/src/smartroute/crowd_consensus/filter.py
+++ b/src/smartroute/crowd_consensus/filter.py
@@ -71,6 +71,8 @@ class HazardReport:
     edge_ids: list[Any] = field(default_factory=list)
     hazard_type: str = "FLOOD"
     reporter_id: str | None = None
+    source_type: str = "citizen"
+    source_id: str | None = None
 
     @classmethod
     def from_source(cls, obj: Any) -> HazardReport:
@@ -102,7 +104,11 @@ class HazardReport:
 
             ts = parse_timestamp_seconds(obj.get("timestamp", 0.0))
             is_off = bool(obj.get("is_official_bulletin", obj.get("is_official", False)))
-            conf = float(obj.get("confidence", 0.95 if is_off else 0.80))
+            source_type = str(obj.get("source_type", "official" if is_off else "citizen"))
+            default_conf = 0.95 if is_off else (0.85 if source_type == "rss_news" else 0.80)
+            conf = float(obj.get("confidence", default_conf))
+            raw_sid = obj.get("source_id") or obj.get("url") or obj.get("article_url") or obj.get("user_id")
+            source_id = str(raw_sid) if raw_sid is not None else None
 
             kind = obj.get("hazard_type", "FLOOD")
             return cls(
@@ -118,6 +124,8 @@ class HazardReport:
                 edge_ids=list(obj.get("edge_ids", [])),
                 hazard_type=str(getattr(kind, "value", kind)).upper(),
                 reporter_id=(str(obj["reporter_id"]) if obj.get("reporter_id") is not None else None),
+                source_type=source_type,
+                source_id=source_id,
             )
 
         # Object duck-typing (e.g. Phuc's ParsedHazardReport)
@@ -140,9 +148,12 @@ class HazardReport:
         lat = getattr(obj, "latitude", None)
         lon = getattr(obj, "longitude", None)
         is_off = getattr(obj, "is_official_bulletin", False)
-        conf = float(getattr(obj, "confidence", 0.95 if is_off else 0.80))
+        source_type = str(getattr(obj, "source_type", None) or ("official" if is_off else "citizen"))
+        default_conf = 0.95 if is_off else (0.85 if source_type == "rss_news" else 0.80)
+        conf = float(getattr(obj, "confidence", default_conf))
         edges = getattr(obj, "edge_ids", [])
         kind = getattr(obj, "hazard_type", "FLOOD")
+        raw_sid = getattr(obj, "source_id", None) or getattr(obj, "url", None)
 
         return cls(
             street=street,
@@ -161,6 +172,8 @@ class HazardReport:
                 if getattr(obj, "reporter_id", None) is not None
                 else None
             ),
+            source_type=source_type,
+            source_id=str(raw_sid) if raw_sid is not None else None,
         )
 
 
@@ -211,6 +224,7 @@ class CrowdConsensusFilter:
 
         has_cand_geo = candidate.latitude is not None and candidate.longitude is not None
         matches: list[HazardReport] = [candidate]
+        seen_sources = {candidate.source_id} if candidate.source_id else set()
         seen_reporters: set[str] = set()
         if require_distinct_reporters and candidate.reporter_id:
             seen_reporters.add(candidate.reporter_id)
@@ -219,6 +233,9 @@ class CrowdConsensusFilter:
             prior = HazardReport.from_source(item)
             if prior.hazard_type != candidate.hazard_type:
                 continue
+            # Deduplicate same RSS article / user submission so it cannot self-quorum
+            if prior.source_id and prior.source_id in seen_sources:
+                continue
 
             # Anti-spam / Sybil guard: ignore duplicate corroborations from the same reporter
             if require_distinct_reporters and prior.reporter_id and prior.reporter_id in seen_reporters:
@@ -250,6 +267,8 @@ class CrowdConsensusFilter:
 
             if matched_prior:
                 matches.append(prior)
+                if prior.source_id:
+                    seen_sources.add(prior.source_id)
                 if require_distinct_reporters and prior.reporter_id:
                     seen_reporters.add(prior.reporter_id)
[exit 0]
```

```text
$ rg -n 'depth_cm|not math.isfinite\(depth\)|TAU_CONF =|require_distinct_reporters:|seen_sources|seen_reporters|if len\(matches\)|if consensus_prob >=' src/smartroute/crowd_consensus/filter.py
93:            # Explicit unit contract: depth_cm (cm -> m) or depth_m / depth (m). No magic cutoff.
94:            if obj.get("depth_cm") is not None:
95:                depth = float(obj["depth_cm"]) / 100.0
102:            if not math.isfinite(depth) or depth < 0.0:
133:        raw_cm = getattr(obj, "depth_cm", None)
144:        if not math.isfinite(depth) or depth < 0.0:
182:TAU_CONF = 0.80
208:        require_distinct_reporters: bool = True,
227:        seen_sources = {candidate.source_id} if candidate.source_id else set()
228:        seen_reporters: set[str] = set()
230:            seen_reporters.add(candidate.reporter_id)
237:            if prior.source_id and prior.source_id in seen_sources:
241:            if require_distinct_reporters and prior.reporter_id and prior.reporter_id in seen_reporters:
271:                    seen_sources.add(prior.source_id)
273:                    seen_reporters.add(prior.reporter_id)
275:        if len(matches) >= self.quorum_count:
288:            if consensus_prob >= self.tau_conf:
[exit 0]
```

```text
$ .venv/bin/python -c 'from math import isclose
from types import SimpleNamespace
from smartroute.crowd_consensus.filter import CrowdConsensusFilter, HazardReport, TAU_CONF
assert TAU_CONF == 0.80
for obj in ({"depth_cm": 25}, {"depth_m": 0.25}, SimpleNamespace(depth_m=0.25)):
    assert HazardReport.from_source(obj).depth_m == 0.25
for depth in (-0.1, float("inf"), float("nan")):
    for obj in ({"depth_m": depth}, SimpleNamespace(depth_m=depth)):
        try:
            HazardReport.from_source(obj)
        except ValueError:
            continue
        raise AssertionError(obj)
f = CrowdConsensusFilter()
reports = [dict(street="D5", timestamp=300, reporter_id=rid, confidence=0.45) for rid in ("a", "b", "c")]
assert not f.evaluate(reports[0], [reports[0]])[0]
assert not f.evaluate(reports[0], reports[1:2])[0]
verified, probability, _ = f.evaluate(reports[0], reports[1:])
assert verified and isclose(probability, 1 - 0.55**3)
print(f"TAU_CONF={TAU_CONF}, 25 cm = 0.25 m, negative/NaN/infinity rejected for dicts and objects")
print(f"Repeated reporter rejected. Two 0.45 reports below threshold; three accepted after aggregation at {probability:.6f}.")'
TAU_CONF=0.8, 25 cm = 0.25 m, negative/NaN/infinity rejected for dicts and objects
Repeated reporter rejected. Two 0.45 reports below threshold; three accepted after aggregation at 0.833625.
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/crowd_consensus/test_filter.py tests/test_suite/test_audit_server_ui_fixes.py::test_f0009_monotonic_depth_units_server_and_filter
.........                                                                [100%]
9 passed in 3.32s
[exit 0]
```

```text
$ .venv/bin/python -m pytest -v tests/crowd_consensus/test_rss_consensus.py
============================= test session starts ==============================
platform darwin -- Python 3.11.17, pytest-9.2.0, pluggy-1.7.0 -- /Users/bao/Documents/ChatGPT/CS252/tmp/dy-demo-merge-wzudstuz/CS252-Group6/.venv/bin/python
cachedir: .pytest_cache
hypothesis profile 'default'
rootdir: /Users/bao/Documents/ChatGPT/CS252/tmp/dy-demo-merge-wzudstuz/CS252-Group6
configfile: pyproject.toml
plugins: cov-7.1.0, hypothesis-6.170.14, anyio-4.16.0
collecting ... collected 6 items

tests/crowd_consensus/test_rss_consensus.py::TestRssCrowdConsensus::test_bridge_preserves_source_and_reporter_identity PASSED [ 16%]
tests/crowd_consensus/test_rss_consensus.py::TestRssCrowdConsensus::test_duplicate_source_id_cannot_self_quorum PASSED [ 33%]
tests/crowd_consensus/test_rss_consensus.py::TestRssCrowdConsensus::test_repeated_history_source_contributes_only_once PASSED [ 50%]
tests/crowd_consensus/test_rss_consensus.py::TestRssCrowdConsensus::test_rss_and_citizen_corroboration_commits_to_overlay PASSED [ 66%]
tests/crowd_consensus/test_rss_consensus.py::TestRssCrowdConsensus::test_rss_default_confidence PASSED [ 83%]
tests/crowd_consensus/test_rss_consensus.py::test_bridge_uses_mock_when_filter_import_fails PASSED [100%]

============================== 6 passed in 0.18s ===============================
[exit 0]
```


## P6 — Generated UI and builder match the approved upstream

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a 2d9b8ec61f5e7072314820f299b22383531ea694 -- smartroute_demo.html build_ui.py
[exit 0]
```

```text
$ git diff --name-status 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- smartroute_demo.html build_ui.py
M	build_ui.py
M	smartroute_demo.html
[exit 0]
```

```text
$ git diff --exit-code 873e7f4b4810baac52fdca77c14d8daaae9a70bd HEAD -- smartroute_demo.html build_ui.py web/static/js/map_core.js web/static/js/user_app.js web/static/user.html tests/test_suite/test_gps_flood_ux.py
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/test_suite/test_gps_flood_ux.py
...                                                                      [100%]
3 passed in 4.07s
[exit 0]
```


## P7 — Web services and report-conformance tests

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- web/services.py tests/routing/test_report_conformance_core.py tests/test_suite/test_report_conformance_modules.py
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/routing/test_report_conformance_core.py tests/test_suite/test_report_conformance_modules.py
..............................................                           [100%]
46 passed in 5.77s
[exit 0]
```


## P8 — Golden route records

```text
$ git diff --exit-code 31fa20db57690b8fa54b64f0100085f5692bfe0a HEAD -- tests/routing/golden/
[exit 0]
```

```text
$ .venv/bin/python -m pytest -q tests/routing/test_regression.py::test_golden
.                                                                        [100%]
1 passed in 1.65s
[exit 0]
```
