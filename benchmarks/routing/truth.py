"""Independent simulation evaluator; frozen YAML, no routing config or formula imports."""

import hashlib
import math
import random
from pathlib import Path

import yaml

PARAMS = yaml.safe_load(Path(__file__).with_name("truth_params.yaml").read_text())


def draw(seed, key, field):
    digest = hashlib.sha256(f"{seed}:{key}:{field}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def truth_speed(edge, data, seed, regime):
    params = PARAMS["regimes"][regime]
    rng = draw(seed, edge, "speed")
    if params["speed_family"] == "lognormal":
        return min(
            params["speed_max_mps"],
            max(
                params["speed_min_mps"],
                rng.lognormvariate(
                    math.log(params["lognormal_median_mps"]), params["lognormal_sigma"]
                ),
            ),
        )
    classes = data.get("highway", "default")
    classes = classes if isinstance(classes, list) else [classes]
    table = PARAMS["speed_kph"]
    base = (
        min(table.get(h.removesuffix("_link"), table["default"]) for h in classes) / 3.6
    )
    return (
        base
        * rng.uniform(*params["speed_noise"])
        * draw(seed, edge, "speed_multiplier").uniform(
            *params.get("edge_speed_multiplier", [1, 1])
        )
    )


def _edge_details(edge, data, vehicle, depth, closed, cf, seed, regime):
    params = PARAMS["regimes"][regime]
    speed = truth_speed(edge, data, seed, regime)
    amplitude = draw(seed, edge, "congestion").uniform(
        *params["congestion_amplitude_multiplier"]
    )
    truth_cf = max(0.05, min(1, 1 - (1 - cf) * amplitude))
    drive = data["length"] / (speed * truth_cf)
    signal = 0.0
    if data.get("signal"):
        # R and G have independent seeded factors per signal node.
        red = PARAMS["signal"]["red_s"] * draw(seed, edge[1], "red").uniform(
            *params["signal_multiplier"]
        )
        green = PARAMS["signal"]["green_s"] * draw(seed, edge[1], "green").uniform(
            *params["signal_multiplier"]
        )
        phase = draw(seed, edge[1], "signal_phase").uniform(0, red + green)
        signal = max(0, red - phase) * PARAMS["signal"]["queue_multiplier"]
    water = max(
        0,
        depth * draw(seed, edge, "depth_factor").uniform(*params["depth_multiplier"])
        + draw(seed, edge, "depth_error").gauss(0, params["depth_error_sigma_m"]),
    )
    clearance = PARAMS["clearance_m"][vehicle.value]
    critical = int(water > min(clearance, 0.50))
    if critical or closed:
        return dict(
            total_s=math.inf,
            critical=critical,
            closures=int(closed),
            drive_s=drive,
            signal_s=signal,
            hazard_s=math.inf,
        )
    baseline = drive + signal
    if params["flood_model"] == "continuous_quadratic":
        duration = baseline * (1 + 4 * (water / clearance) ** 2)
    else:
        duration = (
            baseline
            if water < 0.05
            else baseline * (1 + 2 * (water - 0.05) / (clearance - 0.05))
        )
    return dict(
        total_s=duration,
        critical=0,
        closures=0,
        drive_s=drive,
        signal_s=signal,
        hazard_s=duration - baseline,
    )


def edge_truth(edge, data, vehicle, depth, closed, cf, seed, regime):
    value = _edge_details(edge, data, vehicle, depth, closed, cf, seed, regime)
    return value["total_s"], value["critical"], value["closures"]


def evaluate_route(
    graph, route, vehicle, hazards, congestion_factor, seed, regime="T-base"
):
    values = [
        _edge_details(
            e,
            graph.get_edge_data(*e),
            vehicle,
            *hazards.get(e, (0.0, False)),
            congestion_factor,
            seed,
            regime,
        )
        for e in route.edges
    ]
    return {
        key: sum(v[key] for v in values)
        for key in (
            "total_s",
            "critical",
            "closures",
            "drive_s",
            "signal_s",
            "hazard_s",
        )
    }


def simulated_truth(
    graph, route, vehicle, hazards, congestion_factor, seed, regime="T-base"
):
    value = evaluate_route(
        graph, route, vehicle, hazards, congestion_factor, seed, regime
    )
    return value["total_s"], value["critical"], value["closures"]
