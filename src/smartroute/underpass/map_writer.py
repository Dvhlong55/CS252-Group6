"""Self-contained Leaflet map (data embedded; Leaflet via unpkg CDN, OSM tiles).

Generating the file needs no internet; *viewing* it needs internet for the CDN
script and the OSM tiles.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

WARN_COLOUR = "#d62728"
ROUTE_COLOUR = "#1f77b4"

_TEMPLATE = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>html,body,#map{height:100%;margin:0}
.legend{background:#fff;padding:6px 10px;font:13px sans-serif;border-radius:4px;box-shadow:0 0 4px #0004}
.sw{display:inline-block;width:18px;height:4px;vertical-align:middle;margin-right:6px}</style>
</head><body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = __DATA__;
const map = L.map('map');
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}).addTo(map);
const all = [];
if (DATA.route.length) {
  L.polyline(DATA.route, {color: '__ROUTE__', weight: 5, opacity: 0.85})
    .bindPopup(DATA.route_popup).addTo(map);
  DATA.route.forEach(p => all.push(p));
}
DATA.underpasses.forEach(u => {
  if (u.geometry.length < 2) return;
  L.polyline(u.geometry, {color: '__WARN__', weight: u.on_route ? 8 : 5, opacity: 0.9,
    dashArray: u.on_route ? null : '6 6'}).bindPopup(u.popup).addTo(map);
  u.geometry.forEach(p => all.push(p));
});
if (all.length) map.fitBounds(all); else map.setView([10.81, 106.71], 14);
const legend = L.control({position: 'bottomleft'});
legend.onAdd = () => { const d = L.DomUtil.create('div', 'legend');
  d.innerHTML = '<div><span class="sw" style="background:__ROUTE__"></span>Tuyến đường</div>' +
  '<div><span class="sw" style="background:__WARN__"></span>Hầm chui (nét liền: trên tuyến; nét đứt: không đi qua)</div>' +
  '<div style="max-width:300px;margin-top:4px">' + DATA.basis + '</div>'; return d; };
legend.addTo(map);
</script></body></html>
"""


def _popup(label: str, advice: str, extra: str, basis: str) -> str:
    return (
        f"<b>{html.escape(label)}</b><br>{html.escape(advice)}<br>"
        f"<small>{html.escape(extra)}<br>Cơ sở: {html.escape(basis)}</small>"
    )


def write_map(
    path: Path | str,
    underpass_records: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    route_coords: list[tuple[float, float]],
    *,
    basis: str,
    advice_for: Any,
    route_summary: str = "",
) -> Path:
    """Write the HTML. Underpass polylines on the route are drawn thick/solid.

    `advice_for(record)` returns (label, advice) for an underpass record.
    """
    on_route = {e for w in warnings for e in w["edge_ids"]}
    items = []
    for rec in underpass_records:
        label, advice = advice_for(rec)
        items.append(
            {
                "geometry": [list(p) for p in rec["geometry"]],
                "on_route": rec["edge_id"] in on_route,
                "popup": _popup(
                    label,
                    advice,
                    f"{rec['kind']} | {rec['highway']} | {rec['length_m']:.0f} m | edge {rec['edge_id']}",
                    basis,
                ),
            }
        )
    data = {
        "route": [list(p) for p in route_coords],
        "route_popup": html.escape(route_summary) or "Tuyến đường",
        "underpasses": items,
        "basis": html.escape(basis),
    }
    page = (
        _TEMPLATE.replace("__TITLE__", "SmartRoute - cảnh báo hầm chui")
        .replace("__ROUTE__", ROUTE_COLOUR)
        .replace("__WARN__", WARN_COLOUR)
        .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return path
