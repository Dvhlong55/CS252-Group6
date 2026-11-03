"""Offline interactive road/zone map. Colours are summaries, not flood extent."""

import json
from pathlib import Path


def export_map(path, predictions, manifest, inputs):
    payload = json.dumps({"manifest": manifest, "inputs": inputs,
                          "roads": predictions["edge_pieces"], "zones": predictions["zone_summary"],
                          "edges": predictions["edge_depths"]}, ensure_ascii=False, allow_nan=False)
    # JSON is embedded as data, never interpolated into HTML or executable code.
    payload = payload.replace("<", "\\u003c").replace("&", "\\u0026")
    template = Path(__file__).with_name("area_map.html").read_text(encoding="utf-8")
    Path(path).write_text(template.replace("__AREA_DATA__", payload), encoding="utf-8")
