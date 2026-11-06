# SmartRoute: Traffic Signal Delay Modeling & Proximity Hazard Alerts

> **Owner:** Trần Đức Toàn (25125091) · Group 06 · CSC10014 Computational Thinking  
> **Modules:** M3 (Signal Delay Modeling) & Traffic Alert / Proximity Warning System  
> **Branch:** `feat/traffic-alert-system`  

This package implements discrete intersection delay estimation and real-time hazard proximity warnings for the SmartRoute navigation engine in Bình Thạnh district.

---

## 1. Quickstart & Verification

All modules run completely offline with zero external network dependencies.

```bash
# Set PYTHONPATH to project source root
$env:PYTHONPATH="src"

# Run the complete test suite (20 unit tests)
.venv/bin/python -m unittest discover -s tests/routing -p "test_webster_signal.py"
.venv/bin/python -m unittest discover -s tests/routing -p "test_traffic_alert.py"
```

Expected output:
```text
Ran 11 tests in 0.002s - OK (Signal Delay Suite)
Ran 9 tests in 0.001s  - OK (Proximity Alert Suite)
```

---

## 2. Architecture & File Structure

```text
src/
├── smartroute/
│   ├── signals/                    # Module M3: Intersection signal delay
│   │   ├── __init__.py             # Public exports
│   │   └── webster.py              # V1, V2, V3 Webster models & hourly congestion factors
│   └── alerts/                     # Real-time lookahead hazard detection
│       ├── __init__.py             # Public exports
│       └── proximity.py            # Geodetic scan, Deontic safety rules, AlertPayload
└── smartroute_integrations/
    ├── __init__.py
    └── signal.py                   # Automatic bridge for Thái Bảo's adapter loader (label: signal=toan)

tests/routing/
├── test_webster_signal.py          # 11 unit tests for Webster formulations & integrations
└── test_traffic_alert.py           # 9 unit tests for proximity scanning & Deontic vehicle tiers

docs/traffic_alert/
├── README.md                       # This quickstart & integration guide
└── REPORT_traffic_alert.md         # Full engineering report, CT iterations, and defense Q&A
```

---

## 3. Teammate Integration Guide

### 3.1 For Thái Bảo (`smartroute.routing.adapters`)
The package automatically exports `smartroute_integrations.signal.signal_delay`. When calling `load_integrations()`, the adapter automatically discovers Toàn's module and assigns `label="signal=toan"`:

```python
from smartroute.routing.adapters import load_integrations

integrations = load_integrations()
# Returns: Integrations(signal=signal_delay, label="...,signal=toan,...")
```

### 3.2 For Phạm Tiến Dũng (`feat/flood-predictor`)
Dũng can import `signal_delay` directly into the unified cost function $W(e, t) = W_{\text{base}}(e) + d_{\text{signal}}(\text{head}(e), t) + \Delta W_{\text{hazard}}$:

```python
from smartroute.signals import signal_delay

# R, G in seconds; CF is dimensionless queue congestion multiplier (>= 1.0)
delay_s = signal_delay(red_s=90.0, green_s=30.0, congestion_factor=1.2)
# Result: 40.5s expected delay at intersection
```

### 3.3 For Đỗ Viết Hoàng Long (`demo` / Streamlit UI)
Long calls `check_route_proximity_alerts(...)` during the simulation step on the Folium map:

```python
from smartroute.alerts import check_route_proximity_alerts

alert = check_route_proximity_alerts(
    current_coord=(user_lat, user_lon),
    upcoming_edges=active_route_edges,
    overlay=hazard_overlay,
    vehicle=user_vehicle,           # SCOOTER_AUTO, SEDAN, MOTORBIKE_MANUAL, SUV
    current_time=sim_timestamp,
    lookahead_distance_m=100.0,     # Warning horizon (default 100m)
    current_speed_mps=8.33          # 30 km/h
)

if alert.triggered:
    if alert.level == "CRITICAL":
        st.error(alert.message_vi)
        if alert.reroute_suggested:
            st.warning("⚠️ Đang tự động chuyển hướng sang Failover Path...")
    elif alert.level == "WARNING":
        st.warning(alert.message_vi)
    elif alert.level == "INFO":
        st.info(alert.message_vi)
```

### 3.4 For Đặng Thanh Toàn (`feat/benchmark-eval`)
The test cases in `test_webster_signal.py` provide empirical before/after validation data for the benchmark evaluation pack (see Section 4 in `REPORT_traffic_alert.md`).

---

## 4. Key Engineering Contracts

| Parameter | Unit | Allowed Values | Handling on Failure |
|---|---|---|---|
| `red_s` | Seconds | $[0.0, +\infty)$ | $R=0 \implies \text{delay}=0.0$; negative raises `ValueError` |
| `green_s` | Seconds | $(0.0, +\infty)$ | Non-positive or zero raises `ValueError` |
| `congestion_factor` | Dimensionless | $[1.0, +\infty)$ | $< 1.0$ raises `ValueError` |
| `lookahead_distance_m` | Metres | $> 0.0$ | Default $100.0\text{m}$; edges beyond horizon are skipped |
| `water_depth_m` | Metres | $[0.0, +\infty)$ | Evaluated against vehicle's $H_{\text{safe}}$: $> H_{\text{safe}} \implies \text{CRITICAL}$ |
