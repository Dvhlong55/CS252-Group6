"""Offline interactive road/zone map. Colours are summaries, not flood extent."""

from collections import defaultdict
from html import escape
import json
from pathlib import Path

from shapely.geometry import shape


def export_map(path, predictions, manifest, inputs):
    payload = json.dumps({"manifest": manifest, "inputs": inputs,
                          "roads": predictions["edge_pieces"], "zones": predictions["zone_summary"],
                          "edges": predictions["edge_depths"]}, ensure_ascii=False, allow_nan=False)
    # JSON is embedded as data, never interpolated into HTML or executable code.
    payload = payload.replace("<", "\\u003c").replace("&", "\\u0026")
    template = Path(__file__).with_name("area_map.html").read_text(encoding="utf-8")
    Path(path).write_text(template.replace("__AREA_DATA__", payload), encoding="utf-8")


def export_overview(path, pieces, manifest, inputs, *, rain_zones=None):
    """Render the road layer directly so it is visible without JavaScript."""
    roads = pieces["features"]
    coordinates = [point for road in roads for point in road["geometry"]["coordinates"]]
    zones = [(feature["properties"]["zone_id"], shape(feature["geometry"]))
             for feature in (rain_zones or {}).get("features", [])]
    for _, polygon in zones:
        west, south, east, north = polygon.bounds
        coordinates.extend(((west, south), (east, north)))
    strokes = defaultdict(list)
    cells, cell_labels = [], []
    rain_colors = ("#edf4fa", "#bdddf1", "#78b7da", "#3d8ec3", "#195890", "#d6d8dd")
    if coordinates:
        xs, ys = zip(*coordinates)
        scale = min(920 / max(max(xs) - min(xs), 1e-9),
                    540 / max(max(ys) - min(ys), 1e-9))
        left, top = min(xs), max(ys)

        def project(x, y):
            return 40 + (x-left)*scale, 100 + (top-y)*scale

        def svg_line(points):
            return "M" + "L".join(f"{x:.1f},{y:.1f}"
                                  for x, y in (project(*p) for p in points))

        for road in roads:
            depth = road["properties"]["h_water_m"]
            tier = 5 if depth is None else sum(depth > t for t in (0, .05, .2, .3))
            strokes[5 if rain_zones is not None else tier].append(svg_line(road["geometry"]["coordinates"]))
        for zone_id, polygon in zones:
            key = inputs["zone_rain_sources"].get(zone_id)
            amount = inputs["rain_sources"].get(key, {}).get("rainfall_mm")
            tier = 5 if amount is None else sum(amount > t for t in (0, 5, 20, 40))
            label = "—" if amount is None else f"{amount:g}"
            polygons = [polygon] if polygon.geom_type == "Polygon" else polygon.geoms
            outline = "".join(svg_line(ring.coords) + "Z"
                              for part in polygons if part.geom_type == "Polygon"
                              for ring in (part.exterior, *part.interiors))
            cells.append(f'<path d="{outline}" fill="{rain_colors[tier]}" fill-rule="evenodd" '
                         f'stroke="#416580" stroke-width=".8"><title>{escape(zone_id)} · '
                         f'{label} mm</title></path>')
            point = polygon.representative_point()
            x, y = project(point.x, point.y)
            cell_labels.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
                               f'dominant-baseline="central">{label}</text>')
    colors = ("#b6dcd6", "#74c7df", "#d4a62c", "#eb9865", "#cb5361", "#a3adb6")
    labels = ("0 m", "≤ 0,05 m", "≤ 0,20 m", "≤ 0,30 m", "> 0,30 m", "Thiếu dữ liệu")
    paths = "".join(f'<path d="{"".join(strokes[i])}" stroke="{colors[i]}"/>'
                    for i in (5, 0, 1, 2, 3, 4))
    if rain_zones is not None:
        labels = ("0 mm", "0–5 mm", "5–20 mm", "20–40 mm", "> 40 mm", "Thiếu dữ liệu")
    legend = "".join(
        f'<rect x="{40+155*i}" y="662" width="14" height="14" fill="{color}"/>'
        f'<text x="{60+155*i}" y="674" font-size="14">{label}</text>'
        for i, (color, label) in enumerate(zip(rain_colors if rain_zones is not None else colors, labels)))
    metrics = manifest["metrics"]
    source = "Đường OSM từ M2" if manifest["road_source"] == "m2" else "Đường giả lập"
    elevation = " · Cao độ giả định" if manifest["elevation_mode"] == "assumed" else ""
    if manifest["tide_datum_policy"] == "assumed_offset_scenario":
        elevation += " · Kịch bản offset triều"
    rain = {"fixture": "Mưa giả lập", "open-meteo": "Mưa Open-Meteo",
            "gauge-csv": "Mưa trạm mặt đất", "tomorrow-io": "Mưa Tomorrow.io", "gee-gsmap": "Mưa GSMaP v8 (GEE)",
            "gee-imerg": "Mưa IMERG V07 (GEE)",
            "gee-imerg-final": "Mưa IMERG V07 Final (GEE)"}[inputs["rain_source"]]
    if inputs.get("rain_model") == "ecmwf_ifs":
        rain += " IFS 9 km"
    title = "H_water theo đoạn đường"
    subtitle = (f'{source} · {rain}{elevation} · Chưa hiệu chỉnh · '
                f'{metrics["edge_count_with_depth"]:,}/{metrics["edge_count_returned"]:,} cạnh có H_water')
    if rain_zones is not None:
        title = "Lượng mưa theo ô"
        subtitle = (f'{source} · {rain} · Tổng mm trong {inputs["rain_window_hours"]:g} giờ '
                    f'trước {manifest["time_utc"]} · {len(zones)} ô có đường')
    Path(path).write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700" width="1000" height="700">'
        '<rect width="1000" height="700" fill="#f5f8fb"/>'
        '<g font-family="system-ui,sans-serif" fill="#17324a">'
        f'<text x="40" y="38" font-size="25">{title}</text>'
        f'<text x="40" y="69" font-size="15">{escape(subtitle)}</text>'
        f'{legend}</g>{"".join(cells)}'
        f'<g fill="none" stroke-width="{0.55 if rain_zones is not None else 1.4}">{paths}</g>'
        '<g font-family="system-ui,sans-serif" font-size="12" font-weight="700" fill="#122a3b" '
        'stroke="#fff" stroke-width="2.8" paint-order="stroke" pointer-events="none">'
        f'{"".join(cell_labels)}</g></svg>',
        encoding="utf-8",
    )
